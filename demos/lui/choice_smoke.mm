// Exercise the real settings event loop, including the drawing path.
#define lui_wait host_wait
#define lui_text host_text
#include "wui.mm"
#undef lui_wait
#undef lui_text
#include <cassert>
#include <cstdio>

static std::string heading, greeting, dark;
extern "C" uint32_t lui_text(wui::graphic *g, uint32_t x, uint32_t y, uint32_t width,
                             uint32_t height, uint32_t ink, uint32_t size, uint32_t center,
                             uint32_t offset, const char *p, uint32_t n) {
    if (y==54) heading.assign(p,n);
    if (y==350) greeting.assign(p,n);
    if (y==94 && x>240) dark.assign(p,n);
    return host_text(g,x,y,width,height,ink,size,center,offset,p,n);
}

extern "C" uint32_t lui_wait(Window *w) noexcept {
    @autoreleasepool {
        NSView *view = (__bridge NSView *)w->frame->context().native_view;
        Surface &surface = *w->surface;
        auto click = [&](int x, int y) {
            surface.pointer(1,x,y);
            surface.pointer(2,x,y);
        };
        auto press = [&](unsigned short code, NSString *chars, NSUInteger flags=0) {
            // Exercise WUI synchronously. input_smoke covers the AppKit Tab
            // interception, so this test never waits on unrelated system events.
            if (code==48) {
                surface.key(10,(flags & NSEventModifierFlagShift)!=0);
                return;
            }
            [view keyDown:[NSEvent keyEventWithType:NSEventTypeKeyDown location:NSZeroPoint
                modifierFlags:flags timestamp:NSProcessInfo.processInfo.systemUptime
                windowNumber:view.window.windowNumber context:nil characters:chars
                charactersIgnoringModifiers:chars isARepeat:NO keyCode:code]];
        };
        auto checked = [&](uint32_t id) {
            auto value = lui_state(w,id,0);
            assert(value==100 || value==101);
            return value==101;
        };
        heading.clear(); greeting.clear(); dark.clear();
        NSBitmapImageRep *rep = [view bitmapImageRepForCachingDisplayInRect:view.bounds];
        [view cacheDisplayInRect:view.bounds toBitmapImageRep:rep];
        static unsigned step=0;
        uint32_t expected=0;
        switch (step++) {
        case 0:
            assert(heading=="Appearance" && greeting=="Hello, Liza!" && dark=="Dark");
            assert(checked(2) && !checked(3) && checked(5) && !checked(6));
            assert(lui_state(w,1,0)==1 && lui_state(w,12,0)==3);
            surface.pointer(1,270,112);
            surface.pointer(2,270,140);
            assert(!surface.pending && checked(2));
            click(270,112);
            expected=3;
            break;
        case 1:
            assert(!checked(2) && checked(3) && checked(5) && lui_dark(nullptr));
            click(270,112);
            expected=3;
            break;
        case 2:
            assert(checked(3));
            press(48,@"\t");
            press(124,@"\uf703");
            expected=6;
            break;
        case 3:
            assert(checked(3) && !checked(5) && checked(6));
            assert(heading=="Оформление" && dark=="Тёмное" && greeting=="Привет, Лиза!");
            press(48,@"\t");
            press(49,@" ");
            expected=8;
            break;
        case 4:
            assert(!checked(8) && checked(9) && lui_state(w,9,1)==100 && greeting.empty());
            click(36,320);
            assert(!surface.pending && checked(9));
            [view.window setContentSize:NSMakeSize(600,600)];
            click(520,280);
            expected=8;
            break;
        case 5:
            assert(checked(8) && lui_state(w,9,1)==101);
            press(48,@"\t");
            press(49,@" ");
            expected=9;
            break;
        case 6:
            assert(!checked(9) && greeting=="Привет!");
            press(48,@"\t",NSEventModifierFlagShift);
            press(48,@"\t",NSEventModifierFlagShift);
            press(125,@"\uf701");
            expected=5;
            break;
        case 7:
            assert(checked(5) && !checked(6) && checked(3) && greeting=="Hello!");
            assert(!lui_state(w,6,4));
            surface.key(3);
            assert(!surface.pending && checked(5));
            assert(!lui_state(w,6,5));
            click(280,550);
            expected=11;
            break;
        case 8:
            assert(checked(2) && !checked(3) && checked(5) && checked(8) && checked(9));
            assert(!lui_dark(nullptr) && greeting=="Hello, Liza!");
            [view.window performClose:nil];
            std::puts("LUI: independent radios, checkboxes, keyboard, disabled, resize, locale, reset");
            break;
        default: assert(false);
        }
        assert(surface.pending==expected);
        auto event=host_wait(w);
        if (event!=expected) std::fprintf(stderr,"step %u got %u expected %u\n",step,event,expected);
        assert(event==expected);
        return event;
    }
}
