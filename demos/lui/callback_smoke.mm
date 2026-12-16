// Feed the real canvas and check the Liza form's observable updates.
#define lui_wait_change host_wait_change
#define lui_read host_read
#define lui_update host_update
#define lui_destroy host_destroy
#include "wui.mm"
#undef lui_wait_change
#undef lui_read
#undef lui_update
#undef lui_destroy
#include <cassert>
#include <cstdio>

static unsigned step, reads, updates;
static std::string counts, preview;

extern "C" uint32_t lui_read(Window *w, uint32_t id, void *out) noexcept {
    assert(id == 1);
    ++reads;
    return host_read(w,id,out);
}

extern "C" uint32_t lui_update(Window *w, uint32_t id, const char *p, uint32_t n) noexcept {
    if (id == 6) { counts.assign(p,n); ++updates; }
    if (id == 4) preview.assign(p,n);
    return host_update(w,id,p,n);
}

extern "C" uint32_t lui_wait_change(Window *w) noexcept {
    @autoreleasepool {
        Surface &s = *w->surface;
        NSView *view = (__bridge NSView *)w->frame->context().native_view;
        assert(!s.changes);
        switch (++step) {
            case 1:
                s.key(1);
                s.key(2);
                s.key(0,false,"\n",1);
                assert(!s.pending);
                // Enter the actual blocking wait before the edit is delivered.
                [(id<NSTextInputClient>)view insertText:@"Яx" replacementRange:NSMakeRange(NSNotFound,0)];
                assert(!s.pending);
                [NSApp postEvent:[NSEvent keyEventWithType:NSEventTypeKeyDown location:NSZeroPoint
                    modifierFlags:0 timestamp:NSProcessInfo.processInfo.systemUptime
                    windowNumber:view.window.windowNumber context:nil characters:@"\x7f"
                    charactersIgnoringModifiers:@"\x7f" isARepeat:NO keyCode:51] atStart:NO];
                break;
            case 2:
                assert(counts == "001 / 000" && updates == 1 && reads == 0);
                s.changes = true; // Exercise multiple edits within one native delivery.
                s.key(7);
                s.key(0,false,"Я",2); // same bytes, just collapse selection
                s.key(3);
                s.key(4);
                assert(!s.pending);
                s.key(0,false,"!",1);
                s.key(1); // two notifications, in order
                break;
            case 3:
                assert(updates == 2 && counts == "002 / 000" && s.pending == 196609);
                break;
            case 4:
                assert(updates == 3 && counts == "003 / 000" && reads == 0);
                assert(!lui_update(w,1,"Hello",5) && !s.pending);
                s.pointer(1,80,130);
                s.pointer(2,80,130);
                assert(s.pending == 2);
                break;
            case 5:
                assert(updates == 4 && reads == 1 && preview == "Hello" && counts == "003 / 001");
                s.pointer(1,300,130);
                s.pointer(2,300,130);
                assert(s.pending == 3); // unregistered Close button goes to the manual path
                break;
            default: std::abort();
        }
        return host_wait_change(w);
    }
}

extern "C" uint32_t lui_destroy(Window *w) noexcept {
    assert(step == 5 && updates == 4 && reads == 1);
    auto retained = w->surface;
    retained->dispatch(2);
    auto result = host_destroy(w);
    retained->pointer(1,80,130);
    retained->pointer(2,80,130);
    retained->key(0,false,"x",1);
    assert(retained->closing && !retained->pending && !retained->count);
    std::puts("LUI callbacks: edits, no-op, click, manual fallback, destroy");
    return result;
}
