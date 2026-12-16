// Observe real AppKit drawing and send events through the application's dispatch loop.
#define lui_wait_change host_wait_change
#define lui_update host_update
#define lui_fill host_fill
#include "wui.mm"
#undef lui_wait_change
#undef lui_update
#undef lui_fill
#include <cassert>
#include <cstdio>

static unsigned step, updates, child_x, child_y;
static std::string command;

extern "C" uint32_t lui_fill(wui::graphic *g, uint32_t x, uint32_t y, uint32_t width,
                             uint32_t height, uint32_t color, uint32_t radius) noexcept {
    if (width==184 && height==196 && radius==7) {
        child_x=x;
        child_y=y;
    }
    return host_fill(g,x,y,width,height,color,radius);
}

extern "C" uint32_t lui_update(Window *w, uint32_t id, const char *p, uint32_t n) noexcept {
    assert(id==24);
    command.assign(p,n);
    ++updates;
    return host_update(w,id,p,n);
}

extern "C" uint32_t lui_wait_change(Window *w) noexcept {
    auto &s=*w->surface;
    auto click=[&](unsigned x,unsigned y) { s.pointer(1,x,y); s.pointer(2,x,y); };
    auto check=[&](unsigned left,unsigned top) {
        @autoreleasepool {
            NSView *view=(__bridge NSView *)w->frame->context().native_view;
            child_x=child_y=0;
            auto rep=[view bitmapImageRepForCachingDisplayInRect:view.bounds];
            [view cacheDisplayInRect:view.bounds toBitmapImageRep:rep];
            assert(child_x==left && child_y==top && !s.pending);
        }
    };
    switch (++step) {
        case 1:
            assert(lui_add(w,12,26,"X",1,99,0,0,0)==3); // missing parent
            assert(lui_add(w,13,26,"X",1,5,0,0,0)==1); // too deep
            assert(lui_add(w,12,25,"X",1,1,0,0,0)==2); // duplicate
            click(60,64);
            s.pointer(0,100,196);
            check(208,140); // bottom aligned, shifted up from y=180
            s.pointer(0,186,170); // cross a sibling toward the raised panel
            check(208,140);
            s.pointer(0,209,156);
            s.pointer(0,250,316);
            check(208,140);
            click(250,316); // child above the ordinary Close button
            assert(s.pending==11);
            break;
        case 2:
            assert(updates==1 && command=="Sochi");
            click(60,64);
            s.pointer(0,400,64); // switch directly across headers
            s.pointer(0,370,196);
            check(132,140); // open left and up
            click(240,150);
            assert(s.pending==17);
            break;
        case 3:
            assert(updates==2 && command=="Scarlet");
            s.key(11);
            s.key(6);
            s.key(4);
            check(132,140);
            s.key(15);
            check(0,0);
            s.key(4);
            s.key(6);
            s.key(11);
            assert(s.pending==22);
            break;
        case 4:
            assert(updates==3 && command=="Azure");
            click(60,64);
            s.pointer(0,100,196);
            click(460,290); // outside dismisses without passing through
            check(0,0);
            click(60,64);
            s.pointer(0,100,196);
            s.pointer(3,0,0);
            check(0,0);
            click(60,64);
            click(60,96);
            assert(s.pending==2);
            break;
        case 5:
            assert(updates==4 && command=="Tomsk");
            // A panel taller than the window still exposes its final command.
            for (unsigned id=26; id<=30; ++id)
                assert(!lui_add(w,12,id,"Extra",5,5,0,0,0));
            click(60,64);
            s.pointer(0,100,196);
            s.wheel(250,316,-1200);
            click(250,316);
            assert(s.pop()==30 && !s.pending);
            click(240,290);
            assert(s.pending==25);
            std::puts("LUI menu: bottom and right edges, hover, keyboard, dismiss, dispatch");
            break;
        default: std::abort();
    }
    assert(!s.count);
    return host_wait_change(w);
}
