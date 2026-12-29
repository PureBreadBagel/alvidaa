package main

import (
	"errors"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

var errRefused = errors.New("the board refused the frame")

// findBoard returns the first USB serial port handled by the CH340/CH341 driver.
func findBoard() string {
	ports, _ := filepath.Glob("/dev/ttyUSB*")
	for _, p := range ports {
		driver, err := os.Readlink("/sys/class/tty/" + filepath.Base(p) + "/device/driver")
		if err == nil && strings.HasPrefix(filepath.Base(driver), "ch341") {
			return p
		}
	}
	return ""
}

type board struct{ f *os.File }

func openBoard(path string) (*board, error) {
	fd, err := syscall.Open(path, syscall.O_RDWR|syscall.O_NOCTTY|syscall.O_NONBLOCK|syscall.O_CLOEXEC, 0)
	if err != nil {
		return nil, err
	}
	t := syscall.Termios{Cflag: syscall.CS8 | syscall.CLOCAL | syscall.CREAD | syscall.B500000,
		Ispeed: syscall.B500000, Ospeed: syscall.B500000}
	t.Cc[syscall.VMIN] = 1 // with 0, an empty read looks like end of file to Go
	if _, _, e := syscall.Syscall(syscall.SYS_IOCTL, uintptr(fd), syscall.TCSETS, uintptr(unsafe.Pointer(&t))); e != 0 {
		syscall.Close(fd)
		return nil, e
	}
	return &board{os.NewFile(uintptr(fd), path)}, nil
}

func (b *board) close() { b.f.Close() }

// drain drops bytes left by the bootloader or a rejected frame.
func (b *board) drain() {
	buf := make([]byte, 256)
	b.f.SetReadDeadline(time.Now().Add(10 * time.Millisecond))
	for {
		if n, err := b.f.Read(buf); err != nil || n == 0 {
			return
		}
	}
}

func encode(colors []byte) []byte {
	n := len(colors) / 3
	out := append([]byte{'A', 'L', 'V', '1', byte(n >> 8), byte(n)}, colors...)
	crc := uint16(0xffff) // CRC-16/CCITT-FALSE over count and colours
	for _, b := range out[4:] {
		crc ^= uint16(b) << 8
		for i := 0; i < 8; i++ {
			if crc&0x8000 != 0 {
				crc = crc<<1 ^ 0x1021
			} else {
				crc <<= 1
			}
		}
	}
	return append(out, byte(crc>>8), byte(crc))
}

// send writes one frame and waits until the board has displayed it.
func (b *board) send(colors []byte) error {
	b.f.SetDeadline(time.Now().Add(time.Second))
	if _, err := b.f.Write(encode(colors)); err != nil {
		return err
	}
	reply := make([]byte, 1)
	for {
		n, err := b.f.Read(reply)
		if err != nil {
			return err
		}
		if n == 1 && reply[0] == 0x06 {
			return nil
		}
		if n == 1 && reply[0] == 0x15 {
			b.drain()
			return errRefused
		}
	}
}
