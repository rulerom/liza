// One WUI surface. Liza owns the widget model, pointer transitions and styling.
#import <Cocoa/Cocoa.h>
#include <wui/framework/framework.hpp>
#include <wui/window/window.hpp>
#include <wui/control/panel.hpp>
#include <wui/theme/theme.hpp>
#include <wui/locale/locale.hpp>
#include <cstdlib>
#include <map>
#include <utility>
#include <memory>
#include <string_view>
#include "assets.h"

extern "C" {
size_t lui_model_size();
uint32_t lui_model_read(const void *, uint32_t, void *);
uint32_t lui_model_key(void *, uint32_t, uint32_t, const char *, uint32_t);
void lui_model_init(void *, uint32_t, uint32_t);
uint32_t lui_model_store(void *, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t,
                         const char *, uint32_t);
uint32_t lui_model_pointer(void *, uint32_t, uint32_t, uint32_t);
uint32_t lui_model_paint(const void *, wui::graphic *);
}

namespace {
constexpr uint32_t closed = 5, backend = 6, failure = UINT32_MAX;
// This is the only keyboard target in WUI. Input focus inside the canvas
// belongs to Liza. A plain subscriber would also receive the null-focus send.
struct Canvas final : wui::panel {
    using wui::panel::panel;
    bool focused() const override { return true; }
    bool focusing() const override { return true; }
};
struct Surface {
    std::unique_ptr<void, decltype(&std::free)> model{std::calloc(1, lui_model_size()), std::free};
    bool closing = false;
    uint32_t pending = 0;
    bool changes = false;
    // One AppKit text commit can produce several WUI key notifications.
    uint32_t queue[32]{};
    unsigned head = 0, count = 0;

    uint32_t pop() noexcept {
        auto result = pending;
        if (result == failure) count = 0;
        pending = count ? queue[head] : 0;
        if (count) { head = (head + 1) % 32; --count; }
        return result;
    }
    wui::rect bounds{};
    std::weak_ptr<wui::window> frame;

    void dispatch(uint32_t result) noexcept {
        if (!result) return;
        if (result <= 65535 || (changes && result > 65536)) {
            if (!pending) pending = result;
            else if (count == 32) pending = failure;
            else { queue[(head + count) % 32] = result; ++count; }
        }
        try {
            if (auto window = frame.lock()) window->redraw(bounds);
        } catch (...) { pending = failure; }
    }

    void pointer(uint32_t action, uint32_t x, uint32_t y) noexcept {
        if (!closing) dispatch(lui_model_pointer(model.get(), action, x, y));
    }

    void key(uint32_t action, bool shift=false, const char *p=nullptr, uint32_t n=0) noexcept {
        if (!closing) dispatch(lui_model_key(model.get(), action, shift, p, n));
    }

    void paste(NSString *s) {
        if (s.length > 4096) return;
        NSData *data = [s dataUsingEncoding:NSUTF8StringEncoding];
        if (data.length && data.length <= 4096)
            key(0,false,static_cast<const char *>(data.bytes),uint32_t(data.length));
    }

    void keyboard(const wui::keyboard_event &e) {
        auto k = static_cast<uint8_t>(e.key[0]);
        if (e.type == wui::keyboard_event_type::down) {
            bool shift = e.modifier == wui::vk_lshift || e.modifier == wui::vk_rshift;
            switch (k) {
                case wui::vk_back: key(1); break;
                case wui::vk_del: key(2); break;
                case wui::vk_left: key(3,shift); break;
                case wui::vk_right: key(4,shift); break;
                case wui::vk_home: key(5,shift); break;
                case wui::vk_end: key(6,shift); break;
            }
        } else if (e.type == wui::keyboard_event_type::key) {
            if (e.key_size == 1 && k < 32) {
                switch (k) {
                    case 1: key(7); break;  // Command-A
                    case 3: key(8); break;  // Command-C
                    case 24: key(9); break; // Command-X
                    case 22: // Command-V, one atomic edit
                        paste([NSPasteboard.generalPasteboard stringForType:NSPasteboardTypeString]);
                        break;
                }
            } else key(0,false,e.key,e.key_size);
        }
    }
};
struct Window {
    std::map<uint32_t,std::string> captions;
    std::shared_ptr<Surface> surface = std::make_shared<Surface>();
    std::shared_ptr<wui::window> frame = std::make_shared<wui::window>();
    id observer = nil;
    ~Window() {
        if (observer) [NSNotificationCenter.defaultCenter removeObserver:observer];
    }
};
Window *active = nullptr;

bool load_theme(bool dark) {
    return dark ? wui::set_default_theme_from_json("dark", dark_json)
                : wui::set_default_theme_from_json("light", light_json);
}
bool load_locale(bool ru) {
    return ru ? wui::set_locale_from_json(wui::locale_type::rus, "Russian", ru_json)
              : wui::set_locale_from_json(wui::locale_type::eng, "English", en_json);
}
std::string_view bytes(const char *p, uint32_t n) {
    return n ? std::string_view(p, n) : std::string_view("");
}
}

extern "C" uint32_t lui_measure(const char *p, uint32_t n) noexcept {
    try {
        return wui::measure_text(bytes(p,n), {"Helvetica Neue",18,wui::decorations::normal}).width();
    } catch (...) { return 0; }
}

extern "C" uint32_t lui_clipboard(const char *p, uint32_t n) noexcept {
    @autoreleasepool {
        NSString *s = [[NSString alloc] initWithBytes:p length:n encoding:NSUTF8StringEncoding];
        if (!s) return backend;
        NSPasteboard *board = NSPasteboard.generalPasteboard;
        [board clearContents];
        return [board setString:s forType:NSPasteboardTypeString] ? 0 : backend;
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
                             uint32_t height, uint32_t ink, uint32_t size, uint32_t center, uint32_t offset,
                             const char *p, uint32_t n) noexcept {
    if (!n) return 0;
    try {
        wui::font font{"Helvetica Neue", int(size), wui::decorations::normal};
        auto text = bytes(p,n);
        auto extent = g->measure_text(text, font);
        int left = int(x) - int(offset) + (center ? (int(width)-extent.width())/2 : 0);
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
            static const bool ready = (wui::framework::init(), true);
            if (!ready || !load_theme(false) || !load_locale(false)) return nullptr;
            auto w = std::make_unique<Window>();
            auto surface = w->surface;
            if (!surface->model) return nullptr;
            surface->frame = w->frame;
            surface->bounds = {0,0,int(width),int(height)};
            lui_model_init(surface->model.get(), width, height);
            auto canvas = std::make_shared<Canvas>([surface](wui::graphic &g) {
                if (!surface->closing && lui_model_paint(surface->model.get(), &g))
                    surface->pending = failure;
            });
            // Leave WUI's title bar available to window dragging and close.
            w->frame->add_control(canvas, {0,30,int(width),int(height)});
            w->frame->subscribe([surface](const wui::event &event) {
                surface->keyboard(event.keyboard_event_);
            }, wui::event_type::keyboard, canvas);
            w->frame->subscribe([surface](const wui::event &event) {
                using Mouse = wui::mouse_event_type;
                const auto &m = event.mouse_event_;
                switch (m.type) {
                    case Mouse::move: case Mouse::enter: surface->pointer(0,m.x<0 ? 0 : m.x,m.y); break;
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

extern "C" uint32_t lui_read(Window *w, uint32_t id, void *out) noexcept {
    if (!lui_ready(w) || w->surface->closing) return closed;
    return lui_model_read(w->surface->model.get(),id,out);
}

extern "C" uint32_t lui_update(Window *w, uint32_t id, const char *p, uint32_t n) noexcept {
    auto code = lui_add(w,0,id,p,n,0,0,0,0);
    if (!code) w->captions.erase(id);
    return code;
}

extern "C" uint32_t lui_dark(wui::graphic *) noexcept {
    try { return wui::get_default_theme()->get_name() == "dark"; }
    catch (...) { return 0; }
}

extern "C" uint32_t lui_theme(Window *w, uint32_t dark) noexcept {
    if (!lui_ready(w) || w->surface->closing) return closed;
    try {
        if (!load_theme(dark)) return backend;
        w->frame->update_theme();
        w->frame->redraw(w->surface->bounds);
        return 0;
    } catch (...) { return backend; }
}

static uint32_t translate(Window *w, uint32_t id, const std::string &key) {
    const auto &text = wui::locale("lui",key);
    if (text.empty()) return 3;
    return lui_model_store(w->surface->model.get(),5,id,0,0,0,0,text.data(),text.size());
}

extern "C" uint32_t lui_caption(Window *w, uint32_t id, const char *p, uint32_t n) noexcept {
    if (!lui_ready(w) || w->surface->closing) return closed;
    try {
        std::string key(p,n);
        auto result = translate(w,id,key);
        if (result) return result;
        w->captions[id] = std::move(key);
        w->frame->redraw(w->surface->bounds);
        return 0;
    } catch (...) { return backend; }
}

extern "C" uint32_t lui_locale(Window *w, uint32_t ru) noexcept {
    if (!lui_ready(w) || w->surface->closing) return closed;
    try {
        if (!load_locale(ru)) return backend;
        for (const auto &[id,key] : w->captions) {
            if (translate(w,id,key)) return backend;
        }
        w->frame->redraw(w->surface->bounds);
        return 0;
    } catch (...) { return backend; }
}

extern "C" uint32_t lui_wait(Window *w) noexcept {
    if (!lui_ready(w)) return failure;
    try {
        auto &events = *w->surface;
        // The legacy reader skips edits left over from an opt-in wait.
        while (!events.changes && events.pending > 65536 && events.pending != failure)
            events.pop();
        while (!events.closing && !events.pending) {
            @autoreleasepool {
                NSEvent *event = [NSApp nextEventMatchingMask:NSEventMaskAny
                    untilDate:[NSDate distantFuture] inMode:NSDefaultRunLoopMode dequeue:YES];
                // WUI consumes Tab and Return before keyboard subscribers.
                // Keep composition keys with the input method.
                bool handled = false;
                if (event && event.type == NSEventTypeKeyDown &&
                    !events.closing && event.window == (__bridge NSWindow *)w->frame->context().native_window) {
                    id<NSTextInputClient> view = (id<NSTextInputClient>)event.window.contentView;
                    if (![view hasMarkedText]) {
                        if (event.keyCode == 48) {
                            events.key(10, (event.modifierFlags & NSEventModifierFlagShift) != 0);
                            handled = true;
                        } else if (event.keyCode == 36 || event.keyCode == 76) {
                            events.key(11);
                            handled = true;
                        }
                    }
                }
                if (event && !handled) [NSApp sendEvent:event];
                [NSApp updateWindows];
            }
        }
        if (events.closing) return 0;
        return events.pop();
    } catch (...) { return failure; }
}

extern "C" uint32_t lui_wait_change(Window *w) noexcept {
    if (!lui_ready(w)) return failure;
    w->surface->changes = true;
    const auto result = lui_wait(w);
    w->surface->changes = false;
    return result;
}

extern "C" uint32_t lui_destroy(Window *w) noexcept {
    @autoreleasepool {
        if (!lui_ready(w)) return closed;
        std::unique_ptr<Window> owned(w);
        active = nullptr;
        const bool wasClosing = std::exchange(w->surface->closing, true);
        w->surface->pending = w->surface->count = 0;
        try {
            if (!wasClosing) w->frame->destroy();
            return 0;
        } catch (...) { return backend; }
    }
}
