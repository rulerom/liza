// One WUI surface. Liza owns the widget model, pointer transitions and styling.
#import <Cocoa/Cocoa.h>
#include <wui/framework/framework.hpp>
#include <wui/window/window.hpp>
#include <wui/control/panel.hpp>
#include <wui/theme/theme.hpp>
#include <wui/locale/locale.hpp>
#include <cstdlib>
#include <utility>
#include <memory>
#include <string_view>
#include "assets.h"

extern "C" {
size_t lui_model_size();
void lui_model_init(void *, uint32_t, uint32_t);
uint32_t lui_model_store(void *, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t,
                         const char *, uint32_t);
uint32_t lui_model_pointer(void *, uint32_t, uint32_t, uint32_t);
uint32_t lui_model_paint(const void *, wui::graphic *);
}

namespace {
constexpr uint32_t closed = 5, backend = 6, failure = UINT32_MAX;
struct Surface {
    std::unique_ptr<void, decltype(&std::free)> model{std::calloc(1, lui_model_size()), std::free};
    bool closing = false;
    uint32_t pending = 0;
    wui::rect bounds{};
    std::weak_ptr<wui::window> frame;

    void pointer(uint32_t action, uint32_t x, uint32_t y) noexcept {
        if (closing) return;
        auto result = lui_model_pointer(model.get(), action, x, y);
        if (!result) return;
        if (result <= 65535) pending = pending ? failure : result;
        try {
            if (auto window = frame.lock()) window->redraw(bounds);
        } catch (...) { pending = failure; }
    }
};
struct Window {
    std::shared_ptr<Surface> surface = std::make_shared<Surface>();
    std::shared_ptr<wui::window> frame = std::make_shared<wui::window>();
    id observer = nil;
    ~Window() {
        if (observer) [NSNotificationCenter.defaultCenter removeObserver:observer];
    }
};
Window *active = nullptr;

bool initialize() {
    wui::framework::init();
    return wui::set_default_theme_from_json("light", theme_json) &&
           wui::set_locale_from_json(wui::locale_type::eng, "English", locale_json);
}
std::string_view bytes(const char *p, uint32_t n) {
    return n ? std::string_view(p, n) : std::string_view("");
}
}

extern "C" uint32_t lui_fill(wui::graphic *g, uint32_t x, uint32_t y, uint32_t width,
                             uint32_t height, uint32_t color, uint32_t radius) noexcept {
    try {
        g->draw_rect({int(x),int(y),int(x+width),int(y+height)}, color, color, 0, radius);
        return 0;
    } catch (...) { return backend; }
}

extern "C" uint32_t lui_text(wui::graphic *g, uint32_t x, uint32_t y, uint32_t width,
                             uint32_t height, uint32_t ink, uint32_t size, uint32_t center,
                             const char *p, uint32_t n) noexcept {
    if (!n) return 0;
    try {
        wui::font font{"Helvetica Neue", int(size), wui::decorations::normal};
        auto text = bytes(p,n);
        auto extent = g->measure_text(text, font);
        int left = int(x) + (center ? (int(width)-extent.width())/2 : 0);
        int top = int(y) + (int(height)-extent.height())/2;
        auto context = static_cast<CGContextRef>(g->drawable());
        CGContextSaveGState(context);
        CGContextClipToRect(context, CGRectMake(x,y,width,height));
        g->draw_text({left,top,int(x+width),int(y+height)}, text, ink, font);
        CGContextRestoreGState(context);
        return 0;
    } catch (...) { return backend; }
}

extern "C" Window *lui_open(const char *title, uint32_t len, uint32_t width, uint32_t height) noexcept {
    @autoreleasepool {
        if (![NSThread isMainThread] || active) return nullptr;
        try {
            static const bool ready = initialize();
            if (!ready) return nullptr;
            auto w = std::make_unique<Window>();
            auto surface = w->surface;
            if (!surface->model) return nullptr;
            surface->frame = w->frame;
            surface->bounds = {0,0,int(width),int(height)};
            lui_model_init(surface->model.get(), width, height);
            auto canvas = std::make_shared<wui::panel>([surface](wui::graphic &g) {
                if (!surface->closing && lui_model_paint(surface->model.get(), &g))
                    surface->pending = failure;
            });
            // Leave WUI's title bar available to window dragging and close.
            w->frame->add_control(canvas, {0,30,int(width),int(height)});
            w->frame->subscribe([surface](const wui::event &event) {
                using Mouse = wui::mouse_event_type;
                const auto &m = event.mouse_event_;
                switch (m.type) {
                    case Mouse::move: case Mouse::enter: surface->pointer(0,m.x,m.y); break;
                    case Mouse::left_down: case Mouse::left_double: surface->pointer(1,m.x,m.y); break;
                    case Mouse::left_up: surface->pointer(2,m.x,m.y); break;
                    case Mouse::leave: surface->pointer(3,0,0); break;
                    default: break;
                }
            }, wui::event_type::mouse);
            if (!w->frame->init(bytes(title, len), {-1,-1,int(width),int(height)},
                                wui::window_style::dialog,
                                [surface] { surface->closing = true; })) return nullptr;
            NSWindow *native = (__bridge NSWindow *)w->frame->context().native_window;
            w->observer = [NSNotificationCenter.defaultCenter
                addObserverForName:NSWindowDidResignKeyNotification object:native queue:nil
                usingBlock:^(NSNotification *) { surface->pointer(3,0,0); }];
            [NSApp activateIgnoringOtherApps:YES];
            active = w.release();
            return active;
        } catch (...) { return nullptr; }
    }
}

extern "C" uint32_t lui_ready(Window *w) noexcept {
    return [NSThread isMainThread] && w && active == w;
}

extern "C" uint32_t lui_add(Window *w, uint32_t kind, uint32_t id, const char *p, uint32_t n,
                            uint32_t x, uint32_t y, uint32_t width, uint32_t height) noexcept {
    @autoreleasepool {
        if (!lui_ready(w) || w->surface->closing) return closed;
        auto result = lui_model_store(w->surface->model.get(),kind,id,x,y,width,height,p,n);
        if (result) return result;
        try {
            w->frame->redraw(w->surface->bounds);
            return 0;
        } catch (...) { return backend; }
    }
}

extern "C" uint32_t lui_update(Window *w, uint32_t id, const char *p, uint32_t n) noexcept {
    return lui_add(w,0,id,p,n,0,0,0,0);
}

extern "C" uint32_t lui_wait(Window *w) noexcept {
    if (!lui_ready(w)) return failure;
    try {
        auto &events = *w->surface;
        while (!events.closing && !events.pending) {
            @autoreleasepool {
                NSEvent *event = [NSApp nextEventMatchingMask:NSEventMaskAny
                    untilDate:[NSDate distantFuture] inMode:NSDefaultRunLoopMode dequeue:YES];
                if (event) [NSApp sendEvent:event];
                [NSApp updateWindows];
            }
        }
        if (events.closing) return 0;
        return std::exchange(events.pending, 0u);
    } catch (...) { return failure; }
}

extern "C" uint32_t lui_destroy(Window *w) noexcept {
    @autoreleasepool {
        if (!lui_ready(w)) return closed;
        std::unique_ptr<Window> owned(w);
        active = nullptr;
        try {
            if (!w->surface->closing) w->frame->destroy();
            return 0;
        } catch (...) { return backend; }
    }
}
