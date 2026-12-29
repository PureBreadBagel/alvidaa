"""Host-only regression: one DirectFB connection serves every launcher session."""
from pathlib import Path
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).with_name('native_replacement.cpp')


class GraphicsConnection(unittest.TestCase):
    def test_sessions_share_one_connection(self):
        source = SOURCE.read_text()
        start = source.index('static IDirectFB* graphics_connection=nullptr;')
        end = source.index('#include "native_model_check.hpp"', start)
        # The fake library behaves as seen on the TV: each create keeps something
        # after its release, and the 9th in one process is refused.
        fixture = r'''
#include <cassert>
enum DFBResult { DFB_OK=0, DFB_FAILURE=1, DFB_LIMIT=422552491 };
struct IDirectFB { DFBResult (*Release)(IDirectFB*); };
static int creates=0,releases=0,refuse=0,reused=0;
static DFBResult release_result=DFB_OK;
static DFBResult release(IDirectFB*) { ++releases; return release_result; }
static IDirectFB screen={release};
static void report(const char*) { ++reused; }
static DFBResult create_graphics(IDirectFB** dfb) {
    *dfb=nullptr;
    if(refuse){--refuse;return DFB_FAILURE;}
    if(++creates>8)return DFB_LIMIT;
    *dfb=&screen;return DFB_OK;
}
'''
        fixture += source[start:end]
        fixture += r'''
int main() {
    IDirectFB* dfb=&screen;
    assert(release_graphics()==DFB_OK&&releases==0);          // nothing opened yet

    refuse=1;                                                 // a refusal is passed on
    assert(acquire_graphics(&dfb)==DFB_FAILURE&&!dfb);        // and nothing is kept
    for(int i=0;i<40;++i)assert(acquire_graphics(&dfb)==DFB_OK&&dfb==&screen);
    assert(creates==1&&releases==0&&reused==39);

    assert(release_graphics()==DFB_OK&&releases==1);          // once, at shutdown
    assert(release_graphics()==DFB_OK&&releases==1);

    assert(acquire_graphics(&dfb)==DFB_OK&&creates==2);       // a failed release is reported
    release_result=DFB_FAILURE;
    assert(release_graphics()==DFB_FAILURE&&releases==2);
}
'''
        with tempfile.TemporaryDirectory(prefix='native-graphics-connection-') as tmp:
            cpp = Path(tmp) / 'test.cpp'
            binary = Path(tmp) / 'test'
            cpp.write_text(fixture)
            subprocess.run(['g++', '-std=c++11', '-Wall', '-Wextra', '-Werror',
                            str(cpp), '-o', str(binary)], check=True,
                           capture_output=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=5)

    def test_session_loop_keeps_the_connection_until_shutdown(self):
        source = SOURCE.read_text()
        start = source.index('phase=GRAPHICS;report("graphics-starting")')
        end = source.index('} while(session&&!stopping);', start)
        loop = source[start:end]
        self.assertIn('result=acquire_graphics(&dfb);', loop)
        self.assertNotIn('create_graphics(', loop)
        self.assertNotIn('dfb->Release(dfb)', loop)
        self.assertNotIn('release_graphics()', loop)
        self.assertIn('input_events->Release(input_events)', loop)
        shutdown = source[end:]
        self.assertLess(shutdown.index('release_graphics()'),
                        shutdown.index('report("shutdown-starting")'))


if __name__ == '__main__':
    unittest.main()
