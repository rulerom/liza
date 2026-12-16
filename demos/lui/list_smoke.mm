// Test the application loop, counting both supplied and rendered rows.
#define lui_model_paint observe_paint
#define lui_list_wait host_list_wait
#define lui_list_op host_list_op
#define lui_text host_text
#include "wui.mm"
#undef lui_model_paint
#undef lui_list_wait
#undef lui_list_op
#undef lui_text
#include <cassert>
#include <cstdio>

static unsigned supplied, painted, passes;
static int expected_rows=-1;
static std::string first, last, summary;

// AppKit can repaint more than once for a display request. Count each pass.
extern "C" uint32_t lui_model_paint(const void *, wui::graphic *);
extern "C" uint32_t observe_paint(const void *m, wui::graphic *g) {
    painted=0;
    ++passes;
    auto code=lui_model_paint(m,g);
    if (expected_rows>=0) assert(painted==unsigned(expected_rows));
    return code;
}

extern "C" uint32_t lui_list_op(Window *w, uint32_t id, uint32_t op, uint32_t value,
                                const char *p, uint32_t n) noexcept {
    if (op==1) ++supplied;
    return host_list_op(w,id,op,value,p,n);
}

extern "C" uint32_t lui_text(wui::graphic *g, uint32_t x, uint32_t y, uint32_t width,
                             uint32_t height, uint32_t ink, uint32_t size, uint32_t center,
                             uint32_t offset, const char *p, uint32_t n) {
    if (size==16) {
        if (!painted++) first.assign(p,n);
        last.assign(p,n);
    } else if (size==26 && y>100) summary.assign(p,n);
    return host_text(g,x,y,width,height,ink,size,center,offset,p,n);
}

extern "C" uint32_t lui_list_wait(Window *w, void *rows) noexcept {
    @autoreleasepool {
        static int step=0;
        auto &s=*w->surface;
        NSView *view=(__bridge NSView *)w->frame->context().native_view;
        auto draw=[&](unsigned count) {
            assert(supplied==count);
            supplied=painted=passes=0;
            expected_rows=count;
            NSBitmapImageRep *rep=[view bitmapImageRepForCachingDisplayInRect:view.bounds];
            [view cacheDisplayInRect:view.bounds toBitmapImageRep:rep];
            expected_rows=-1;
            assert(passes && painted==count);
        };
        auto op=[&](unsigned action,unsigned index) {
            return host_list_op(w,2,action,index,"",0);
        };
        auto mouse=[&](NSEventType type,int x,int y) {
            NSPoint point=[view convertPoint:NSMakePoint(x,y) toView:nil];
            NSEvent *event=[NSEvent mouseEventWithType:type location:point modifierFlags:0
                timestamp:NSProcessInfo.processInfo.systemUptime windowNumber:view.window.windowNumber
                context:nil eventNumber:0 clickCount:1 pressure:1];
            if (type==NSEventTypeLeftMouseDown) [view mouseDown:event];
            if (type==NSEventTypeLeftMouseDragged) [view mouseDragged:event];
            if (type==NSEventTypeLeftMouseUp) [view mouseUp:event];
            assert(!s.pending);
        };
        // At the initial size the track spans y=102..418. Grab 12 points
        // inside the 24-point thumb. Verify the row requests at each stop.
        static unsigned drag=0;
        if (step==1 && drag<5) {
            draw(10);
            switch (drag++) {
            case 0:
                assert(first=="Row 1");
                mouse(NSEventTypeLeftMouseDown,406,210);
                mouse(NSEventTypeLeftMouseUp,406,210);
                break;
            case 1:
                assert(first=="Row 11");
                mouse(NSEventTypeLeftMouseDown,406,114);
                mouse(NSEventTypeLeftMouseUp,406,114);
                assert(!op(1,10)); // click at the rounded position did not jump
                mouse(NSEventTypeLeftMouseDown,406,114);
                mouse(NSEventTypeLeftMouseDragged,390,260);
                break;
            case 2:
                assert(first=="Row 499996");
                s.pointer(4,0,0);
                mouse(NSEventTypeLeftMouseDragged,300,490);
                mouse(NSEventTypeLeftMouseUp,300,490);
                break;
            case 3:
                assert(last=="Row 1000000");
                mouse(NSEventTypeLeftMouseDown,406,200);
                mouse(NSEventTypeLeftMouseUp,406,200);
                break;
            case 4:
                assert(last=="Row 999990");
                mouse(NSEventTypeLeftMouseDown,406,406);
                mouse(NSEventTypeLeftMouseDragged,406,40);
                mouse(NSEventTypeLeftMouseUp,406,40);
                break;
            }
            assert(op(0,0)==100);
            return host_list_wait(w,rows);
        }
        uint32_t expected=65536;
        switch (step++) {
        case 0:
            assert(op(0,0)==100 && op(3,1000000)==1 && op(1,10)==1);
            break;
        case 1:
            draw(10);
            assert(first=="Row 1" && last=="Row 10");
            s.wheel(40,120,-60);
            s.wheel(40,120,-60);
            break;
        case 2:
            draw(10);
            assert(first=="Row 2" && last=="Row 11");
            s.pointer(1,60,115);
            s.pointer(2,60,155);
            assert(!s.pending && op(0,0)==100);
            s.pointer(1,60,115);
            s.pointer(2,60,115);
            expected=65538;
            break;
        case 3:
            assert(op(0,0)==102 && !supplied);
            mouse(NSEventTypeLeftMouseDown,406,114);
            s.pointer(3,0,0);
            mouse(NSEventTypeLeftMouseDragged,406,405);
            mouse(NSEventTypeLeftMouseUp,406,405);
            assert(!op(1,1) && op(0,0)==102);
            s.key(6);
            expected=65538;
            break;
        case 4:
            assert(op(0,0)==1000100);
            break;
        case 5:
            draw(10);
            assert(first=="Row 999991" && last=="Row 1000000" && summary=="Selected: 1000000");
            s.key(11);
            expected=131074;
            break;
        case 6:
            [view.window setContentSize:NSMakeSize(520,606)];
            break;
        case 7:
            draw(12);
            assert(first=="Row 999989" && last=="Row 1000000" && summary=="Activated: 1000000");
            s.pointer(1,80,560);
            s.pointer(2,80,560);
            expected=4;
            break;
        case 8:
            assert(op(0,0)==101);
            break;
        case 9:
            draw(12);
            assert(first=="Row 1" && last=="Row 12" && summary=="Selected: 1");
            assert(op(2,1000001)==1 && op(2,0)==0 && op(0,0)==100);
            draw(0);
            assert(op(2,2)==0);
            break;
        case 10:
            draw(2);
            assert(first=="Row 1" && last=="Row 2");
            assert(!op(3,1) && op(0,0)==102 && !s.pending);
            // Without overflow the right edge belongs to the row again.
            s.pointer(1,486,112);
            s.pointer(2,486,112);
            assert(s.pending==65538 && op(0,0)==101);
            s.pending=0;
            [view.window performClose:nil];
            std::puts("LUI: million rows, scrollbar, wheel, selection, activation, resize, reset");
            expected=0;
            break;
        default: assert(false);
        }
        if (expected!=65536) assert(s.pending==expected);
        auto event=host_list_wait(w,rows);
        assert(event==expected);
        return event;
    }
}
