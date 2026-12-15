// Wrap only the blocking wait in the test build. Run the actual Liza counter.
#define lui_wait host_wait
#include "wui.mm"
#undef lui_wait
#include <cassert>
#include <cstdio>

extern "C" uint32_t lui_wait(Window *w) noexcept {
    @autoreleasepool {
        static unsigned step = 0;
        assert(lui_ready(w) && step < 4);
        auto label = w->find(3);
        assert(label && label->label);
        const char *expected[] = {"0", "1", "2", "0"};
        assert(label->label->get_text() == expected[step]);
        NSView *view = (__bridge NSView *)w->frame->context().native_view;
        assert(view.window);
        if (step == 3) {
            [view.window performClose:nil];
            assert(host_wait(w) == 0);
            assert(lui_update(w, 3, "x", 1) == closed);
            std::puts("LUI: 0 -> 1 -> 2 -> 0 -> Close");
            return 0;
        }
        NSPoint point = [view convertPoint:NSMakePoint(step == 2 ? 270 : 90, 145) toView:nil];
        for (auto type : {NSEventTypeLeftMouseDown, NSEventTypeLeftMouseUp}) {
            NSEvent *event = [NSEvent mouseEventWithType:type location:point modifierFlags:0
                timestamp:NSProcessInfo.processInfo.systemUptime windowNumber:view.window.windowNumber
                context:nil eventNumber:0 clickCount:1 pressure:1];
            [NSApp postEvent:event atStart:NO];
        }
        ++step;
        return host_wait(w);
    }
}
