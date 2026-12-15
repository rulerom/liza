// Test the real WUI canvas and observe the primitives submitted by Liza.
#define lui_wait host_wait
#define lui_text host_text
#define lui_fill host_fill
#include "wui.mm"
#undef lui_wait
#undef lui_text
#undef lui_fill
#include <cassert>
#include <cstdio>

static std::string label;
static uint32_t first_fill;

extern "C" uint32_t lui_text(wui::graphic *g, uint32_t x, uint32_t y, uint32_t width,
                             uint32_t height, uint32_t ink, uint32_t size, uint32_t center, uint32_t offset,
                             const char *p, uint32_t n) {
    if (y == 58) label.assign(p,n);
    return host_text(g,x,y,width,height,ink,size,center,offset,p,n);
}
extern "C" uint32_t lui_fill(wui::graphic *g, uint32_t x, uint32_t y, uint32_t width,
                            uint32_t height, uint32_t color, uint32_t radius) {
    if (x == 28) first_fill = color;
    return host_fill(g,x,y,width,height,color,radius);
}

static NSEvent *mouse(NSView *view, NSEventType type, int x, int y) {
    NSPoint point = [view convertPoint:NSMakePoint(x,y) toView:nil];
    return [NSEvent mouseEventWithType:type location:point modifierFlags:0
        timestamp:NSProcessInfo.processInfo.systemUptime windowNumber:view.window.windowNumber
        context:nil eventNumber:0 clickCount:1 pressure:1];
}

static uint32_t draw(NSView *view) {
    first_fill = 0;
    label.clear();
    NSBitmapImageRep *rep = [view bitmapImageRepForCachingDisplayInRect:view.bounds];
    [view cacheDisplayInRect:view.bounds toBitmapImageRep:rep];
    // Check the rendered client area, including contrast behind the counter.
    NSColor *bg = [[rep colorAtX:rep.pixelsWide/2 y:rep.pixelsHigh/2]
        colorUsingColorSpace:NSColorSpace.sRGBColorSpace];
    assert(bg.redComponent > 0.9 && bg.greenComponent > 0.9 && bg.blueComponent > 0.9);
    assert(first_fill && !label.empty());
    return first_fill;
}

extern "C" uint32_t lui_wait(Window *w) noexcept {
    @autoreleasepool {
        static unsigned step = 0;
        assert(lui_ready(w) && step < 4);
        NSView *view = (__bridge NSView *)w->frame->context().native_view;
        assert(view.window);
        const char *expected[] = {"0", "1", "2", "0"};
        draw(view);
        assert(label == expected[step]);
        if (step == 0) {
            [view mouseMoved:mouse(view,NSEventTypeMouseMoved,208,145)];
            auto normal = draw(view);
            [view mouseMoved:mouse(view,NSEventTypeMouseMoved,28,126)];
            auto hover = draw(view);
            [view mouseDown:mouse(view,NSEventTypeLeftMouseDown,90,145)];
            auto pressed = draw(view);
            assert(normal != hover && hover != pressed && pressed != normal);
            [view mouseDragged:mouse(view,NSEventTypeLeftMouseDragged,270,145)];
            assert(draw(view) == normal);
            [view mouseUp:mouse(view,NSEventTypeLeftMouseUp,270,145)];
            assert(!w->surface->pending);
            [view mouseDown:mouse(view,NSEventTypeLeftMouseDown,90,145)];
            [view mouseExited:mouse(view,NSEventTypeMouseMoved,0,0)];
            [view mouseUp:mouse(view,NSEventTypeLeftMouseUp,90,145)];
            assert(!w->surface->pending);
        }
        if (step == 3) {
            // An overlapping button wins over the older one. A label above
            // both remains transparent. Test the half-open right boundary.
            assert(lui_add(w,1,4,"Top",3,60,130,50,32) == 0);
            assert(lui_add(w,2,5,"",0,60,130,50,32) == 0);
            for (int x : {109, 110}) {
                [view mouseDown:mouse(view,NSEventTypeLeftMouseDown,x,145)];
                [view mouseUp:mouse(view,NSEventTypeLeftMouseUp,x,145)];
                assert(w->surface->pending == (x == 109 ? 4u : 1u));
                w->surface->pending = 0;
            }
            [view.window performClose:nil];
            assert(host_wait(w) == 0);
            assert(lui_update(w, 3, "x", 1) == closed);
            std::puts("LUI: hover, press, drag, cancel, 0 -> 1 -> 2 -> 0 -> Close");
            return 0;
        }
        for (auto type : {NSEventTypeLeftMouseDown, NSEventTypeLeftMouseUp})
            [NSApp postEvent:mouse(view,type,step == 2 ? 270 : 90,145) atStart:NO];
        ++step;
        return host_wait(w);
    }
}
