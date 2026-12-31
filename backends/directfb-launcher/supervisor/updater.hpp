#pragma once

// On-TV launcher update: `alvidaa-supervisor --update-check` and `--update-apply`.
//
// The UI can only ask for a check or an install; it never supplies a path, URL or
// version. A release is accepted only when a key in <install>/release-keys signed its
// version and checksums (see release-keys/README.md), so the TLS connection, which
// this TV cannot authenticate, does not have to be trusted.
//
// Everything is downloaded, verified and unpacked under <install>/staged while Home
// is still running. The running launcher is only stopped once the new files are ready,
// and <install>/previous uses the same layout as `./alvidaa update`.

#include "hex_json.hpp"
#include "process_guard.hpp"
#include "sha256.hpp"

#include <algorithm>
#include <cerrno>
#include <csignal>
#include <cstdlib>
#include <dirent.h>
#include <fcntl.h>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <sys/file.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/wait.h>
#include <ctime>
#include <unistd.h>
#include <vector>

namespace alvidaa {
namespace supervisor {

static const char kReleaseManifestName[] = "alvidaa-release.json";
static const char kReleaseBundleName[] = "alvidaa-directfb-armv7.tar.gz";

struct UpdaterConfig {
    std::string install_dir;
    std::string release_url;     // .../releases
    std::string busybox;         // Has wget, tar and cp; empty: first usable one on the TV
    std::string openssl;
    std::string log_file;        // Where boot.sh sends the supervisor's output
    uint64_t start_timeout_ms;
    uint64_t settle_ms;
    uint64_t go_timeout_ms;      // How long to wait for the user to come back from an app
    GuardConfig guard;

    UpdaterConfig()
        : release_url("https://github.com/carteakey/alvidaa/releases"),
          openssl("/usr/local/bin/openssl"),
          log_file("/dev/shm/alvidaa-directfb-supervisor.log"),
          start_timeout_ms(120000), settle_ms(10000), go_timeout_ms(600000) {}
};

inline std::string update_status_path(const std::string& boot_state_dir) { return boot_state_dir + "/update.json"; }
inline std::string update_go_path(const std::string& boot_state_dir) { return boot_state_dir + "/update.go"; }

// "v4.10" -> {4, 10}; anything else is not a release.
inline bool parse_release_version(const std::string& tag, std::vector<unsigned>& out) {
    out.clear();
    if (tag.size() < 4 || tag.size() > 24 || tag[0] != 'v') return false;
    size_t digits = 0;
    unsigned value = 0;
    for (size_t i = 1; i <= tag.size(); ++i) {
        if (i == tag.size() || tag[i] == '.') {
            if (!digits) return false;
            out.push_back(value);
            digits = value = 0;
        } else if (tag[i] >= '0' && tag[i] <= '9' && ++digits <= 6) {
            value = value * 10 + unsigned(tag[i] - '0');
        } else {
            return false;
        }
    }
    return out.size() >= 2;
}

// What Home settings shows, or an empty string when this TV cannot update itself.
// Trust only the manifest for the installed version: a computer may have updated it since.
inline std::string update_snapshot(const std::string& install_dir, const std::string& boot_state_dir,
                                   const std::string& openssl) {
    std::string raw, installed, available, phase = "idle", message;
    picojson::value v;
    if (access(openssl.c_str(), X_OK) != 0 || access((install_dir + "/release-keys").c_str(), F_OK) != 0 ||
        !read_proc_file(install_dir + "/manifest.json", raw) || !parse_json(raw, v) || !v.is<picojson::object>()) return "";
    json_string(v.get<picojson::object>(), "release", installed);
    double at = 0;
    if (read_proc_file(update_status_path(boot_state_dir), raw, 4096) && parse_json(raw, v) && v.is<picojson::object>()) {
        const picojson::object& o = v.get<picojson::object>();
        json_string(o, "available", available);
        json_string(o, "phase", phase);
        json_string(o, "message", message);
        const auto when = o.find("at");
        if (when != o.end() && when->second.is<double>()) at = when->second.get<double>();
    }
    std::vector<unsigned> next, current;
    if (!parse_release_version(available, next) || (parse_release_version(installed, current) && next <= current)) available.clear();
    if (phase != "idle" && phase != "done" && phase != "failed") {
        int fd = open((boot_state_dir + "/update.lock").c_str(), O_RDWR | O_CLOEXEC | O_NOFOLLOW);
        if (fd < 0 || flock(fd, LOCK_EX | LOCK_NB) == 0) {
            phase = "failed";
            message = "The last update was interrupted";
        }
        if (fd >= 0) close(fd);
    }
    picojson::object o;
    o["schema"] = picojson::value(1.0);
    o["installed"] = picojson::value(installed);
    o["available"] = picojson::value(available);
    o["phase"] = picojson::value(phase);
    o["message"] = picojson::value(message);
    o["at"] = picojson::value(at);
    return picojson::value(o).serialize() + "\n";
}

class Updater {
public:
    explicit Updater(const UpdaterConfig& cfg)
        : cfg_(cfg), dir_(cfg.install_dir), staged_(dir_ + "/staged"), previous_(dir_ + "/previous") {
        if (cfg_.busybox.empty()) {
            for (const char* path : {"/usr/local/bin/busybox", "/var/local/busybox", "/var/local/tvtools/busybox"}) {
                if (access(path, X_OK) == 0 && run({path, "wget", "--help"}, 5000)) {
                    cfg_.busybox = path;
                    break;
                }
            }
        }
    }

    // Can this TV check signatures and return to stock Home without a reboot?
    bool supported() const {
        return !cfg_.guard.restore_reboot && !cfg_.busybox.empty() && access(cfg_.openssl.c_str(), X_OK) == 0 &&
               !release_keys().empty() && !cfg_.guard.boot_state_dir.empty();
    }

    int check() {
        if (!lock()) return 0;  // Another check or install is already reporting.
        try {
            begin("checking");
            find_release();
            report("idle", "");
            return finish(0);
        } catch (const std::exception& e) {
            report("idle", e.what());  // Not "failed": a daily check must not interrupt anyone.
            return finish(1);
        }
    }

    int apply() {
        if (!lock()) return 0;
        bool stopped = false;
        try {
            begin("downloading");
            require(enabled(), "The launcher is turned off");
            clear_finished_backup();
            find_release();
            require(!available_.empty(), "Already up to date");
            prepare();
            wait_for_home();
            report("installing", "");
            save_previous();
            require(stop_launcher(), "Home did not close; nothing was changed");
            stopped = true;
            require(enabled(), "The launcher was turned off; nothing was changed");
            put_in_place(staged_ + "/new");
            start_and_verify();
        } catch (const std::exception& e) {
            const std::string reason = e.what();
            if (stopped) return roll_back(reason);
            if (saved_) remove_tree(previous_);  // Our own copy; the installed files were never touched.
            report("failed", reason);
            return finish(1);
        }
        remove_tree(previous_);
        installed_ = available_;
        available_.clear();
        report("done", "Updated to " + installed_);
        return finish(0);
    }

private:
    typedef std::vector<std::string> Args;

    static void require(bool ok, const std::string& message) {
        if (!ok) throw std::runtime_error(message);
    }

    static std::string read_all(const std::string& path) {
        std::ifstream in(path.c_str(), std::ios::binary);
        require(bool(in), "Cannot read " + path);
        return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
    }

    static picojson::object read_object(const std::string& path) {
        picojson::value v;
        require(parse_json(read_all(path), v) && v.is<picojson::object>(), "Unreadable file: " + path);
        return v.get<picojson::object>();
    }

    static void make_dir(const std::string& path, mode_t mode) {
        require(mkdir(path.c_str(), mode) == 0 && chmod(path.c_str(), mode) == 0, "Cannot create " + path);
    }

    static void move(const std::string& from, const std::string& to) {
        require(rename(from.c_str(), to.c_str()) == 0, "Cannot move " + from);
    }

    static bool is_kind(const std::string& path, mode_t kind) {
        struct stat st = {};
        return lstat(path.c_str(), &st) == 0 && (st.st_mode & S_IFMT) == kind;
    }

    // Own process group, no input, bounded output size and time.
    static pid_t spawn(const Args& args, bool detached, bool vendor_libs) {
        std::vector<char*> argv;
        for (const std::string& a : args) argv.push_back(const_cast<char*>(a.c_str()));
        argv.push_back(nullptr);
        pid_t pid = fork();
        if (pid != 0) return pid;
        if (detached) setsid(); else setpgid(0, 0);
        int null = open("/dev/null", O_RDWR);
        for (int fd = 0; fd < 3; ++fd) dup2(null, fd);
        for (int fd = 3; fd < 256; ++fd) close(fd);
        if (!detached) {
            struct rlimit limit = {64u << 20, 64u << 20};
            setrlimit(RLIMIT_FSIZE, &limit);
        }
        signal(SIGTERM, SIG_DFL);
        signal(SIGPIPE, SIG_DFL);
        if (vendor_libs) {  // The TV's openssl, which wget also uses, needs its own libraries.
            setenv("LD_LIBRARY_PATH", "/usr/local/lib:/basic/lib:/3rd/ULI/lib", 1);
            setenv("PATH", "/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", 1);
        }
        execv(argv[0], argv.data());
        _exit(127);
    }

    static bool run(const Args& args, uint64_t timeout_ms, bool vendor_libs = true) {
        pid_t pid = spawn(args, false, vendor_libs);
        if (pid < 0) return false;
        const uint64_t deadline = monotonic_ms() + timeout_ms;
        int status = 0;
        while (waitpid(pid, &status, WNOHANG) == 0) {
            if (monotonic_ms() >= deadline) {
                kill(-pid, SIGKILL);  // wget starts its own openssl process.
                waitpid(pid, &status, 0);
                return false;
            }
            sleep_ms(50);
        }
        return WIFEXITED(status) && WEXITSTATUS(status) == 0;
    }

    void remove_tree(const std::string& path) const {
        struct stat st = {};
        if (lstat(path.c_str(), &st) != 0) return;
        if (S_ISDIR(st.st_mode)) {
            if (DIR* d = opendir(path.c_str())) {
                while (struct dirent* e = readdir(d)) {
                    const std::string name = e->d_name;
                    if (name != "." && name != "..") remove_tree(path + "/" + name);
                }
                closedir(d);
            }
            rmdir(path.c_str());
        } else {
            unlink(path.c_str());
        }
    }

    Args release_keys() const {
        Args keys;
        const std::string dir = dir_ + "/release-keys";
        if (DIR* d = opendir(dir.c_str())) {
            while (struct dirent* e = readdir(d)) {
                const std::string name = e->d_name;
                if (name.size() > 4 && name.compare(name.size() - 4, 4, ".pub") == 0) keys.push_back(dir + "/" + name);
            }
            closedir(d);
        }
        return keys;
    }

    bool lock() {
        lock_fd_ = open((cfg_.guard.boot_state_dir + "/update.lock").c_str(), O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600);
        return lock_fd_ >= 0 && flock(lock_fd_, LOCK_EX | LOCK_NB) == 0;
    }

    void begin(const char* phase) {
        json_string(read_object(dir_ + "/manifest.json"), "release", installed_);
        remove_tree(staged_);
        unlink(update_go_path(cfg_.guard.boot_state_dir).c_str());
        report(phase, "");
        require(supported(), "This TV cannot check release signatures; update from a computer");
        make_dir(staged_, 0700);
    }

    int finish(int rc) {
        remove_tree(staged_);
        sync();
        return rc;
    }

    void report(const char* phase, const std::string& message) const {
        picojson::object o;
        o["schema"] = picojson::value(1.0);
        o["installed"] = picojson::value(installed_);
        o["available"] = picojson::value(available_);
        o["phase"] = picojson::value(std::string(phase));
        o["message"] = picojson::value(message);
        o["at"] = picojson::value(double(wall_ms()));
        write_atomic_file(update_status_path(cfg_.guard.boot_state_dir), picojson::value(o).serialize() + "\n", 0600);
    }

    bool enabled() const {
        return access((dir_ + "/enabled").c_str(), F_OK) == 0 && access((dir_ + "/disabled").c_str(), F_OK) != 0;
    }

    void download(const std::string& path, const std::string& name, uint64_t timeout_ms) const {
        require(run({cfg_.busybox, "wget", "-q", "-O", staged_ + "/" + name, cfg_.release_url + path + name}, timeout_ms),
                "Could not get the release from GitHub; check the TV's internet connection");
    }

    // Sets available_ when the newest signed release is newer than the installed one.
    void find_release() {
        const std::string manifest = staged_ + "/" + kReleaseManifestName, sig = std::string(kReleaseManifestName) + ".sig";
        download("/latest/download/", kReleaseManifestName, 30000);
        download("/latest/download/", sig, 30000);
        bool trusted = false;
        for (const std::string& key : release_keys()) {
            trusted = trusted || run({cfg_.openssl, "dgst", "-sha256", "-verify", key,
                                      "-signature", staged_ + "/" + sig, manifest}, 15000);
        }
        require(trusted, "The update is not signed by a trusted alvidaa key");
        release_ = read_object(manifest);
        std::string tag;
        std::vector<unsigned> next, current;
        require(json_string(release_, "release", tag) && parse_release_version(tag, next), "The release has no valid version");
        // Never go backwards: an old release is still validly signed.
        if (!parse_release_version(installed_, current) || next > current) available_ = tag;
    }

    void prepare() {
        struct statvfs fs = {};
        require(statvfs(dir_.c_str(), &fs) == 0 && uint64_t(fs.f_bavail) * fs.f_frsize >= (64u << 20),
                "Not enough free space on the TV");
        const picojson::value& files = release_["files"];
        std::string expected, actual;
        require(files.is<picojson::object>() && json_string(files.get<picojson::object>(), kReleaseBundleName, expected),
                "The release has no launcher bundle");
        download("/download/" + available_ + "/", kReleaseBundleName, 300000);
        const std::string archive = staged_ + "/" + kReleaseBundleName, bundle = staged_ + "/bundle";
        require(sha256_file(archive, actual, 64u << 20) && actual == expected, "The download is damaged");
        make_dir(bundle, 0700);
        require(run({cfg_.busybox, "tar", "-xzf", archive, "-C", bundle}, 60000), "Could not unpack the update");
        unlink(archive.c_str());
        lay_out(bundle, staged_ + "/new");
        require(run({staged_ + "/new/bin/alvidaa-supervisor", "--self-check"}, 15000, false), "The new version does not run on this TV");
    }

    // Turn the unpacked bundle into the installed layout, with its manifest.
    void lay_out(const std::string& bundle, const std::string& out) {
        make_dir(out, 0755);
        for (const char* name : {"/bin", "/assets", "/release-keys"}) make_dir(out + name, 0755);
        const picojson::object listing = read_object(bundle + "/bundle.json");
        const auto files = listing.find("files");
        require(files != listing.end() && files->second.is<picojson::array>(), "The bundle has no file list");
        picojson::array installed;
        for (const picojson::value& v : files->second.get<picojson::array>()) {
            std::string path, expected, actual, target;
            require(v.is<picojson::object>() && json_string(v.get<picojson::object>(), "path", path) &&
                    json_string(v.get<picojson::object>(), "sha256", expected), "The bundle's file list is invalid");
            mode_t mode = 0644;
            const size_t slash = path.rfind('/');
            const std::string parent = path.substr(0, slash == std::string::npos ? 0 : slash), name = path.substr(slash + 1);
            if (path == "ui/native-replacement-fmtv") { target = "/bin/alvidaa-ui"; mode = 0755; }
            else if (path == "supervisor/alvidaa-supervisor") { target = "/bin/alvidaa-supervisor"; mode = 0755; }
            else if (path == "supervisor/boot.sh") { target = "/boot.sh"; mode = 0755; }
            else if (parent == "supervisor/release-keys") target = "/release-keys/" + name;
            else if (parent == "assets") target = "/assets/" + name;
            else continue;  // Build records stay out of the install.
            require(!name.empty() && name[0] != '.', "The bundle's file list is invalid");
            const std::string source = bundle + "/" + path;
            require(is_kind(source, S_IFREG) && sha256_file(source, actual, 64u << 20) && actual == expected,
                    "The bundle has a damaged file: " + path);
            require(chmod(source.c_str(), mode) == 0, "Cannot prepare " + path);
            struct stat st = {};
            require(stat(source.c_str(), &st) == 0, "Cannot prepare " + path);
            move(source, out + target);
            picojson::object entry;
            entry["tvPath"] = picojson::value(dir_ + target);
            entry["bytes"] = picojson::value(double(st.st_size));
            entry["sha256"] = picojson::value(actual);
            installed.push_back(picojson::value(entry));
        }
        for (const char* name : {"/bin/alvidaa-ui", "/bin/alvidaa-supervisor", "/boot.sh"})
            require(is_kind(out + name, S_IFREG), "This release can only be installed from a computer");
        picojson::object manifest = read_object(dir_ + "/manifest.json");
        // The TV's own model profile stays as it is.
        const picojson::value old_files = manifest["files"];
        if (old_files.is<picojson::array>()) {
            for (const picojson::value& v : old_files.get<picojson::array>()) {
                std::string path;
                if (v.is<picojson::object>() && json_string(v.get<picojson::object>(), "tvPath", path) &&
                    path == dir_ + "/model-profile.json") installed.push_back(v);
            }
        }
        manifest["files"] = picojson::value(installed);
        manifest["release"] = picojson::value(available_);
        char stamp[32];
        const time_t now = time(nullptr);
        struct tm utc = {};
        gmtime_r(&now, &utc);
        strftime(stamp, sizeof(stamp), "%Y-%m-%dT%H:%M:%SZ", &utc);
        manifest["upgradedAtUtc"] = picojson::value(std::string(stamp));
        require(write_atomic_file(out + "/manifest.json", picojson::value(manifest).serialize(true) + "\n", 0644),
                "Cannot write the new manifest");
    }

    // The supervisor answers only while Home is on screen, so an open app is never interrupted.
    void wait_for_home() const {
        report("ready", "");
        const std::string go = update_go_path(cfg_.guard.boot_state_dir);
        const uint64_t deadline = monotonic_ms() + cfg_.go_timeout_ms;
        while (access(go.c_str(), F_OK) != 0) {
            require(monotonic_ms() < deadline, "Update cancelled because an app stayed open; nothing was changed");
            sleep_ms(200);
        }
        unlink(go.c_str());
    }

    // A complete copy left by an interrupted update may be the only good version.
    // Discard it only if the files in place are exactly what their manifest says.
    void clear_finished_backup() const {
        if (access((previous_ + "/manifest.json").c_str(), F_OK) == 0) {
            const picojson::object manifest = read_object(dir_ + "/manifest.json");
            const auto files = manifest.find("files");
            bool intact = files != manifest.end() && files->second.is<picojson::array>();
            if (intact) {
                for (const picojson::value& v : files->second.get<picojson::array>()) {
                    std::string path, expected, actual;
                    intact = intact && v.is<picojson::object>() && json_string(v.get<picojson::object>(), "tvPath", path) &&
                             json_string(v.get<picojson::object>(), "sha256", expected) &&
                             sha256_file(path, actual, 64u << 20) && actual == expected;
                }
            }
            require(intact, "An earlier update was interrupted; run ./alvidaa update on a computer to repair it");
        }
        remove_tree(previous_);
    }

    void copy(const std::string& from, const std::string& to) const {
        require(run({cfg_.busybox, "cp", "-a", from, to}, 60000), "Cannot copy " + from);
    }

    void save_previous() {
        make_dir(previous_, 0700);
        saved_ = true;
        for (const char* name : {"/bin", "/assets", "/release-keys", "/boot.sh", "/enabled"}) {
            if (access((dir_ + name).c_str(), F_OK) == 0) copy(dir_ + name, previous_ + name);
        }
        sync();
        copy(dir_ + "/manifest.json", previous_ + "/manifest.json");  // Last: it marks the copy complete.
        sync();
    }

    void put_in_place(const std::string& from) const {
        sync();
        const std::string old = staged_ + "/old";
        remove_tree(old);
        make_dir(old, 0700);
        for (const char* name : {"/bin", "/assets", "/release-keys"}) {
            if (!is_kind(from + name, S_IFDIR)) continue;
            if (is_kind(dir_ + name, S_IFDIR)) move(dir_ + name, old + name);
            move(from + name, dir_ + name);
        }
        for (const char* name : {"/boot.sh", "/manifest.json"}) move(from + name, dir_ + name);
        sync();
    }

    ProcIdentity running_supervisor() const {
        std::string text, start;
        picojson::value v;
        uint32_t pid = 0;
        if (!read_proc_file(cfg_.guard.pid_file, text, 4096) || !parse_json(text, v) || !v.is<picojson::object>() ||
            !json_uint32(v.get<picojson::object>(), "pid", pid) || !json_string(v.get<picojson::object>(), "start", start))
            return ProcIdentity();
        const ProcIdentity id = read_proc_identity(cfg_.guard.proc_root, pid_t(pid));
        return id.start == start ? id : ProcIdentity();
    }

    // Ask only: the supervisor restores stock Home itself, and must never be killed halfway.
    bool stop_launcher() const {
        const ProcIdentity id = running_supervisor();
        if (!id.valid) return true;
        owned_kill(cfg_.guard.proc_root, id, SIGTERM);
        const uint64_t deadline = monotonic_ms() + 60000;
        while (same_identity(read_proc_identity(cfg_.guard.proc_root, id.pid), id)) {
            if (monotonic_ms() >= deadline) return false;
            sleep_ms(200);
        }
        return true;
    }

    std::string launcher_log() const {
        std::string all;
        for (const std::string& path : {cfg_.log_file, cfg_.guard.boot_state_dir + "/supervisor.log"}) {
            std::ifstream in(path.c_str(), std::ios::binary);
            if (in) all.append(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
        }
        return all;
    }

    void start_and_verify() const {
        unlink(fallback_marker_path(cfg_.guard).c_str());
        const std::string before = launcher_log();
        require(spawn({"/bin/sh", dir_ + "/boot.sh"}, true, false) > 0, "Cannot start the launcher");
        const uint64_t deadline = monotonic_ms() + cfg_.start_timeout_ms;
        while (monotonic_ms() < deadline) {
            require(access(fallback_marker_path(cfg_.guard).c_str(), F_OK) != 0, "The new version did not start");
            const std::string log = launcher_log();
            const size_t from = log.compare(0, before.size(), before) == 0 ? before.size() : 0;
            const ProcIdentity id = running_supervisor();
            if (id.valid && log.find("\"stage\":\"first-frame\"", from) != std::string::npos) {
                sleep_ms(cfg_.settle_ms);
                // The supervisor restarts a crashing Home a few times, so being alive is not enough.
                require(same_identity(running_supervisor(), id) &&
                        launcher_log().find("\"stage\":\"launcher-restart\"", from) == std::string::npos,
                        "The new version stopped just after starting");
                return;
            }
            sleep_ms(500);
        }
        throw std::runtime_error("The new version drew nothing");
    }

    int roll_back(const std::string& reason) {
        try {
            require(stop_launcher(), "Home did not close");
            const std::string back = staged_ + "/back";
            remove_tree(back);
            copy(previous_, back);
            put_in_place(back);
            start_and_verify();
        } catch (const std::exception& e) {
            // Keep `previous`: `./alvidaa update` finishes from it.
            report("failed", reason + ". Going back also failed (" + e.what() + "); run ./alvidaa update on a computer");
            return finish(1);
        }
        remove_tree(previous_);
        report("failed", reason + ". The previous version is back");
        return finish(1);
    }

    UpdaterConfig cfg_;
    std::string dir_, staged_, previous_, installed_, available_;
    picojson::object release_;
    int lock_fd_ = -1;
    bool saved_ = false;
};

}  // namespace supervisor
}  // namespace alvidaa
