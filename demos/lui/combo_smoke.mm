// Exercise the same Liza model and dispatch loop as the interactive demo.
#define lui_wait_change host_wait_change
#define lui_update host_update
#define lui_fill host_fill
#include "wui.mm"
#undef lui_wait_change
#undef lui_update
#undef lui_fill
#include <cassert>
#include <cstdio>

static unsigned step, updates;
static std::string label;
static unsigned preview_y, selection_y;

extern "C" uint32_t lui_fill(wui::graphic *g, uint32_t x, uint32_t y, uint32_t width,
                             uint32_t height, uint32_t color, uint32_t radius) noexcept {
    if (height == 32 && radius == 4) {
        if (color == 0xe6f1ff || color == 0x243b59) preview_y = y;
        if (color == 0xc3dcff || color == 0x335589) selection_y = y;
    }
    return host_fill(g,x,y,width,height,color,radius);
}

extern "C" uint32_t lui_update(Window *w, uint32_t id, const char *p, uint32_t n) noexcept {
    assert(id == 4);
    ++updates;
    label.assign(p,n);
    return host_update(w,id,p,n);
}

extern "C" uint32_t lui_wait_change(Window *w) noexcept {
    auto &s = *w->surface;
    auto click = [&](unsigned y) { s.pointer(1,80,y); s.pointer(2,80,y); };
    auto selected = [&]() { return lui_list_op(w,1,0,0,"",0); };
    auto check_rows = [&](unsigned preview, unsigned selection) {
        @autoreleasepool {
            NSView *view = (__bridge NSView *)w->frame->context().native_view;
            preview_y = selection_y = 0;
            auto rep = [view bitmapImageRepForCachingDisplayInRect:view.bounds];
            [view cacheDisplayInRect:view.bounds toBitmapImageRep:rep];
            assert(preview_y == preview && selection_y == selection);
            assert(!s.pending);
        }
    };
    s.changes = true;
    switch (++step) {
        case 1:
            s.wheel(80,100,120); // already first
            s.wheel(80,170,-120); // outside
            assert(!s.pending && selected() == 101);
            s.wheel(80,100,-120); // no focus or click
            assert(s.pending == 196609 && selected() == 102);
            break;
        case 2:
            assert(updates == 1 && label == "02 / 001");
            s.wheel(80,100,480);
            assert(s.pending == 196609 && selected() == 101);
            break;
        case 3:
            assert(updates == 2 && label == "01 / 002");
            assert(lui_list(w,6,0,24,64,200,40,0,1) == 1);
            assert(lui_list(w,6,0,24,64,200,40,257,1) == 1);
            assert(lui_list_op(w,1,2,5,"",0) == 1);
            assert(selected() == 101);
            click(100);
            s.pointer(0,80,170);
            check_rows(160,128);
            s.pointer(0,80,210);
            check_rows(192,128);
            s.pointer(0,390,210); // scrollbar
            check_rows(0,128);
            s.pointer(0,80,140); // selected row keeps its own color
            check_rows(0,128);
            s.pointer(0,80,210);
            s.pointer(4,0,0);
            check_rows(0,128);
            s.key(13);
            assert(!s.pending && selected() == 101);
            s.key(15);
            click(100);
            click(140); // first row again
            click(100);
            click(325); // outside
            assert(!s.pending && selected() == 101);
            click(100);
            click(174);
            assert(s.pending == 196609 && selected() == 102);
            break;
        case 4:
            assert(updates == 3 && label == "02 / 003");
            s.key(14);
            s.key(6);
            assert(selected() == 102 && !s.pending);
            s.key(11);
            assert(selected() == 110 && s.pending == 196609);
            break;
        case 5:
            assert(updates == 4 && label == "10 / 004");
            s.wheel(80,100,-120);
            assert(!s.pending && selected() == 110);
            click(100);
            s.pointer(0,80,150);
            check_rows(128,288);
            s.wheel(80,150,480);
            check_rows(128,0);
            assert(!s.pending && selected() == 110);
            click(290); // sixth option above the Close button
            assert(selected() == 106 && s.pending == 196609);
            break;
        case 6:
            assert(updates == 5 && label == "06 / 005");
            assert(!lui_list_op(w,1,3,3,"",0));
            assert(!s.pending && selected() == 104);
            assert(!lui_list(w,6,0,24,280,200,40,4,1));
            click(300); // upward popup
            s.key(13);
            s.pointer(3,0,0);
            assert(!s.pending && lui_list_op(w,6,0,0,"",0) == 101);
            assert(!lui_list(w,7,0,250,42,100,36,1,0));
            s.changes = false;
            click(300);
            click(190);
            assert(s.pop() == 65542 && !s.pending);
            click(275);
            assert(s.pending == 2);
            std::puts("LUI ComboBox: preview, cancel, commit, scroll, overlay, callback, close");
            break;
        default: std::abort();
    }
    assert(!s.count);
    s.changes = false;
    if (s.has_lists) { uint32_t rows[3]{}; return lui_list_wait(w,rows); }
    return host_wait_change(w);
}
