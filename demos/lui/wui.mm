// macOS host for LUI v1. No WUI objects or borrowed byte views cross events.
#import <Cocoa/Cocoa.h>
#include <wui/framework/framework.hpp>
#include <wui/window/window.hpp>
#include <wui/control/button.hpp>
#include <wui/control/text.hpp>
#include <wui/theme/theme.hpp>
#include <wui/locale/locale.hpp>
#include <array>
#include <utility>
#include <memory>
#include <string_view>
#include "assets.h"

namespace {
enum Code : uint32_t { ok, invalid, duplicate, missing, full, closed, backend };
constexpr uint32_t failure = UINT32_MAX;
struct Events {
    bool closing = false;
    uint32_t pending = 0;
};
struct Control {
    uint32_t id = 0;
    std::shared_ptr<wui::button> button;
    std::shared_ptr<wui::text> label;
};
struct Window {
    std::shared_ptr<Events> events = std::make_shared<Events>();
    std::shared_ptr<wui::window> frame = std::make_shared<wui::window>();
    std::array<Control, 32> controls{};
    uint32_t width, height;

    Control *find(uint32_t id) {
        for (auto &item : controls)
            if (item.id == id) return &item;
        return nullptr;
    }
};
Window *active = nullptr; // Main thread only. One owner until explicit destroy.

bool initialize() {
    wui::framework::init();
    return wui::set_default_theme_from_json("light", theme_json) &&
           wui::set_locale_from_json(wui::locale_type::eng, "English", locale_json);
}
std::string_view bytes(const char *p, uint32_t n) {
    return n ? std::string_view(p, n) : std::string_view("");
}
}

extern "C" Window *lui_open(const char *title, uint32_t len, uint32_t width, uint32_t height) noexcept {
    @autoreleasepool {
        if (![NSThread isMainThread] || active) return nullptr;
        try {
            static const bool ready = initialize();
            if (!ready) return nullptr;
            auto w = std::make_unique<Window>();
            w->width = width;
            w->height = height;
            if (!w->frame->init(bytes(title, len), {-1,-1,int(width),int(height)},
                                wui::window_style::dialog,
                                [events=w->events] { events->closing = true; })) return nullptr;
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
        if (!lui_ready(w) || w->events->closing) return closed;
        if (!id || id > 65535 || !width || !height || x >= w->width || y >= w->height ||
            width > w->width-x || height > w->height-y) return invalid;
        if (w->find(id)) return duplicate;
        auto slot = w->find(0);
        if (!slot) return full;
        try {
            wui::rect bounds{int(x),int(y),int(x+width),int(y+height)};
            Control item;
            item.id = id;
            if (kind == 1) {
                item.button = std::make_shared<wui::button>(bytes(p,n), [events=w->events,id] {
                    events->pending = events->pending ? failure : id;
                });
                w->frame->add_control(item.button, bounds);
            } else if (kind == 2) {
                item.label = std::make_shared<wui::text>(bytes(p,n));
                w->frame->add_control(item.label, bounds);
            } else return invalid;
            *slot = std::move(item);
            return ok;
        } catch (...) { return backend; }
    }
}

extern "C" uint32_t lui_update(Window *w, uint32_t id, const char *p, uint32_t n) noexcept {
    @autoreleasepool {
        if (!lui_ready(w) || w->events->closing) return closed;
        if (!id || id > 65535) return invalid;
        auto item = w->find(id);
        if (!item) return missing;
        try {
            if (item->button) item->button->set_caption(bytes(p,n));
            else item->label->set_text(bytes(p,n));
            return ok;
        } catch (...) { return backend; }
    }
}

extern "C" uint32_t lui_wait(Window *w) noexcept {
    if (!lui_ready(w)) return failure;
    try {
        auto &events = *w->events;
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
            if (!w->events->closing) w->frame->destroy();
            return ok;
        } catch (...) { return backend; }
    }
}
