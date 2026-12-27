/* T-23 tool-execution interrupt: a Lua count hook that polls a watch fd.
 * Blood stored closures cannot capture, so the hook lives in C; the fd is
 * fixed per run through fx_hook_install (single-threaded host, one script
 * at a time). A readable watch fd (byte from the pump, or EOF/HUP when the
 * writer closes) raises a Lua error and unwinds the script. The fd is
 * nonblocking: a quiet pipe costs one EAGAIN read per 65536 VM instructions. */
#include "lua.h"
#include "lauxlib.h"
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>

static int fx_watch_fd = -1;

static void fx_hook(lua_State *L, lua_Debug *ar) {
  (void)ar;
  if (fx_watch_fd < 0) return;
  char buf[64];
  ssize_t n;
  do {
    n = read(fx_watch_fd, buf, sizeof buf);
  } while (n < 0 && errno == EINTR);
  if (n > 0 || (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK)) {
    luaL_error(L, "script interrupted (Ctrl+C/Ctrl+D)");
  }
}

/* Install (fd >= 0) or remove (fd < 0) the interrupt hook on L. The fd is
 * borrowed, never owned; the caller keeps it open for the whole run. */
void fx_hook_install(lua_State *L, int fd) {
  fx_watch_fd = fd;
  if (fd >= 0) {
    int fl = fcntl(fd, F_GETFL, 0);
    if (fl >= 0) (void)fcntl(fd, F_SETFL, fl | O_NONBLOCK);
    lua_sethook(L, fx_hook, LUA_MASKCOUNT, 65536);
  } else {
    lua_sethook(L, NULL, 0, 0);
  }
}
