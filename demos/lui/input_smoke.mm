// Drive the same form as a user. Capture the host's drawing arguments and
// isolate clipboard writes so the test cannot change the system pasteboard.
#define lui_wait host_wait
#define lui_text host_text
#define lui_clipboard host_clipboard
#include "wui.mm"
#undef lui_wait
#undef lui_text
#undef lui_clipboard
#include <cassert>
#include <cstdio>

static std::string input, preview, copied, heading;
static uint32_t heading_ink;
static uint32_t shift_x, field_width, clear_x, theme_width, language_x, language_width, footer_y;

extern "C" uint32_t lui_clipboard(const char *p, uint32_t n) {
    copied.assign(p,n);
    return 0;
}
extern "C" uint32_t lui_text(wui::graphic *g, uint32_t x, uint32_t y, uint32_t width,
                             uint32_t height, uint32_t ink, uint32_t size, uint32_t center,
                             uint32_t offset, const char *p, uint32_t n) {
    if (y == 58) { heading.assign(p,n); heading_ink=ink; }
    if (y == 106) { input.assign(p,n); shift_x=offset; field_width=width; }
    if (y == 224) preview.assign(p,n);
    if (y==166 && width==130) clear_x=x;
    if (y>=290 && x==28) { theme_width=width; footer_y=y; }
    if (y>=290 && x>28) { language_x=x; language_width=width; }
    return host_text(g,x,y,width,height,ink,size,center,offset,p,n);
}

static void draw(NSView *view) {
    input.clear();
    preview.clear();
    NSBitmapImageRep *rep = [view bitmapImageRepForCachingDisplayInRect:view.bounds];
    [view cacheDisplayInRect:view.bounds toBitmapImageRep:rep];
}

static NSEvent *key(NSView *view, unsigned short code, NSString *chars, NSUInteger flags=0) {
    return [NSEvent keyEventWithType:NSEventTypeKeyDown location:NSZeroPoint modifierFlags:flags
        timestamp:NSProcessInfo.processInfo.systemUptime windowNumber:view.window.windowNumber
        context:nil characters:chars charactersIgnoringModifiers:chars isARepeat:NO keyCode:code];
}
static void insert(NSView *view, NSString *s) {
    [(id<NSTextInputClient>)view insertText:s replacementRange:NSMakeRange(NSNotFound,0)];
}

extern "C" uint32_t lui_wait(Window *w) noexcept {
    @autoreleasepool {
        static int step = 0;
        NSView *view = (__bridge NSView *)w->frame->context().native_view;
        Surface &surface = *w->surface;
        static int appearance = 0;
        if (appearance < 5) {
            if (!appearance) {
                assert(lui_caption(w,2,"title",5)==1);
                assert(lui_caption(w,1,"unknown",7)==3);
                insert(view,@"Liza • Привет!");
                [view keyDown:key(view,123,@"\uf702",NSEventModifierFlagShift)];
                draw(view);
                assert(clear_x==302 && field_width==386 && theme_width==196);
                surface.pointer(1,320,180);
                [view.window setContentSize:NSMakeSize(601,450)];
                surface.pointer(2,460,180);
                assert(!surface.pending);
                draw(view);
                // Fits at 601 but not at the minimum. Failure must not move Clear.
                assert(lui_place(w,1,10,2,300,42,0,0,0,"More",4)==1);
                draw(view);
                assert(field_width==527 && clear_x==443 && footer_y==384);
                assert(theme_width==267 && language_x==307 && language_width==266);
                assert(lui_model_pointer(surface.model.get(),1,460,180)==65536);
                assert(lui_model_pointer(surface.model.get(),2,460,180)==4);
                // The old Clear position now belongs to Show.
                surface.pointer(1,320,180);
                surface.pointer(2,320,180);
                assert(surface.pending==3);
                surface.pending=0;
                [view.window setContentSize:NSMakeSize(460,356)];
                draw(view);
                assert(clear_x==302 && field_width==386 && footer_y==290);
            }
            draw(view);
            bool dark = appearance==1 || appearance==2;
            bool russian = appearance==2 || appearance==3;
            assert(heading == (russian ? "Ваше сообщение" : "Your message"));
            assert(heading_ink == (dark ? 0xf2f5fc : 0x172b43));
            assert(input == "Liza • Привет!");
            if (appearance++ < 4) {
                int x = appearance%2 ? 80 : 300;
                surface.pointer(1,x,305);
                surface.pointer(2,x,305);
                return host_wait(w);
            }
            insert(view,@"?");
            draw(view);
            assert(input=="Liza • Привет?");
            assert(!lui_update(w,2,"",0));
            assert(!lui_update(w,1,"Manual",6));
            assert(!lui_locale(w,1));
            draw(view);
            assert(heading=="Manual");
        }
        if (step++ == 0) {
            insert(view,@"AЯ🙂B");
            [view keyDown:key(view,123,@"\uf702")];
            [view keyDown:key(view,51,@"\x7f")];
            draw(view);
            assert(input == "AЯB");
            [view keyDown:key(view,123,@"\uf702",NSEventModifierFlagShift)];
            [view keyDown:key(view,8,@"c",NSEventModifierFlagCommand)];
            assert(copied == "Я");
            [view keyDown:key(view,7,@"x",NSEventModifierFlagCommand)];
            draw(view);
            assert(input == "AB");
            insert(view,@"🙂");
            surface.key(5);
            surface.key(2);
            draw(view);
            assert(input == "🙂B");
            [view keyDown:key(view,0,@"a",NSEventModifierFlagCommand)];
            surface.paste(@"Привет");
            surface.paste(@"abc\ndef");
            surface.key(0,false,"\xff",1);
            surface.key(0,false,"a\nb",3);
            draw(view);
            assert(input == "Привет");
            assert(lui_update(w,2,"\n",1)==1);
            std::string large(4095,'x');
            assert(!lui_update(w,2,large.data(),large.size()));
            insert(view,@"🙂");
            draw(view);
            assert(input == large && shift_x>0);
            insert(view,@"!");
            insert(view,@"?");
            draw(view);
            assert(input == large+"!");
            assert(!lui_update(w,2,"end",3));
            surface.pointer(1,30,110);
            surface.pointer(2,30,110);
            assert(!surface.pending);
            insert(view,@"Я");
            draw(view);
            assert(input == "Яend");
            surface.pointer(1,30,110);
            surface.pointer(0,420,110);
            surface.pointer(2,420,110);
            [view keyDown:key(view,8,@"c",NSEventModifierFlagCommand)];
            assert(copied=="Яend");
            assert(!lui_add(w,3,6,"second",6,28,246,150,30));
            [NSApp postEvent:key(view,48,@"\t") atStart:NO];
            [NSApp postEvent:key(view,36,@"\r") atStart:NO];
            return host_wait(w);
        }
        draw(view);
        if (step == 2) {
            assert(preview=="Яend");
            insert(view,@"other");
            draw(view);
            assert(input=="Яend");
            [NSApp postEvent:key(view,48,@"\t",NSEventModifierFlagShift) atStart:NO];
            [NSApp postEvent:key(view,36,@"\r") atStart:NO];
            return host_wait(w);
        }
        if (step == 3) {
            insert(view,@"new");
            draw(view);
            assert(input=="new" && preview=="Яend");
            surface.pointer(1,320,180);
            surface.pointer(2,320,180);
            assert(surface.pending==4);
            return host_wait(w);
        }
        assert(step==4 && input.empty() && preview.empty());
        insert(view,@"ready");
        draw(view);
        assert(input=="ready");
        // Append a narrow button to the centered action row. Check both edges.
        assert(!lui_place(w,1,10,2,60,20,0,0,0,"More",4));
        auto click = [&](int x, int y) {
            surface.pointer(1,x,y);
            surface.pointer(2,x,y);
            auto result = surface.pending;
            surface.pending=0;
            return result;
        };
        assert(click(400,176)==0 && click(400,177)==10);
        assert(click(400,196)==10 && click(400,197)==0);
        // Additional 30pt row follows the footer. Its child aligns to the bottom.
        assert(!lui_place(w,6,4,1,0,30,2,0,2,"",0));
        assert(!lui_place(w,1,11,4,0,16,0,0,0,"End",3));
        assert(click(29,315)==0 && click(30,309)==0 && click(30,310)==11);
        [view.window performClose:nil];
        std::puts("LUI: layout, resize, themes, localized captions, UTF-8 edits, selection, bounds, focus, submit, clear");
        return host_wait(w);
    }
}
