// One WUI surface. Liza owns the widget model, pointer transitions and styling.
#import <Cocoa/Cocoa.h>
#import <ImageIO/ImageIO.h>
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
uint32_t lui_model_add_list(void *, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t);
uint32_t lui_model_list_op(void *, uint32_t, uint32_t, uint32_t, const char *, uint32_t);
uint32_t lui_model_request(void *, void *);
uint32_t lui_model_wheel(void *, uint32_t, uint32_t, uint32_t, uint32_t);
uint32_t lui_model_choice(void *, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t,
                          uint32_t, uint32_t, uint32_t, const char *, uint32_t);
uint32_t lui_model_state(void *, uint32_t, uint32_t);
uint32_t lui_model_resize(void *, uint32_t, uint32_t);
uint32_t lui_model_place(void *, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t,
                         uint32_t, uint32_t, uint32_t, const char *, uint32_t);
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
    int64_t wheel_delta = 0;
    bool has_lists = false;
    bool rows_updated = false;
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
        // ComboBox can share either the virtual list or the callback loop.
        // List selection, activation, text edit and combo commit use distinct tags.
        if (result > 262144 && result <= 327679)
            result = (has_lists ? 65536 : 196608) + (result - 262144);
        if (result != 65536 && (result <= 196608 || changes)) {
            if (!pending) pending = result;
            else if (count == 32) pending = failure;
            else { queue[(head + count) % 32] = result; ++count; }
        }
        try {
            if (auto window = frame.lock()) window->redraw(bounds);
        } catch (...) { pending = failure; }
    }

    void wheel(int x, int y, int delta) noexcept {
        if (closing || x<0 || y<0) return;
        wheel_delta += delta;
        auto steps = wheel_delta / 120;
        wheel_delta %= 120;
        if (steps) dispatch(lui_model_wheel(model.get(),x,y,steps>0,uint32_t(steps>0 ? steps : -steps)));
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
                case wui::vk_up: key(12); break;
                case wui::vk_down: key(13); break;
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
            } else key(e.key_size == 1 && k == ' ' ? 14 : 0,false,e.key,e.key_size);
        }
    }
};
using OwnedLuiImage = std::unique_ptr<CGImage, decltype(&CGImageRelease)>;
struct Window {
    std::map<uint32_t,OwnedLuiImage> pictures;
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

extern "C" Window *lui_open(const char *title, uint32_t len, uint32_t width, uint32_t height, uint32_t resizable) noexcept {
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
                    case Mouse::move: case Mouse::enter: surface->pointer(0,m.x<0 ? 0 : m.x,m.y<0 ? 0 : m.y); break;
                    case Mouse::left_down: case Mouse::left_double: surface->pointer(1,m.x,m.y); break;
                    case Mouse::left_up: surface->pointer(2,m.x,m.y<0 ? 0 : m.y); break;
                    case Mouse::wheel: surface->wheel(m.x,m.y,m.wheel_delta); break;
                    case Mouse::leave: surface->pointer(4,0,0); break;
                    default: break;
                }
            }, wui::event_type::mouse);
            auto style = wui::window_style::dialog;
            if (resizable) {
                style = style | wui::window_style::resizable;
                std::weak_ptr<Canvas> weak = canvas;
                w->frame->subscribe([surface,weak](const wui::event &event) {
                    const auto &e = event.internal_event_;
                    if (surface->closing || e.type != wui::internal_event_type::size_changed) return;
                    if (e.x == surface->bounds.right && e.y == surface->bounds.bottom) return;
                    if (lui_model_resize(surface->model.get(), e.x, e.y)) return;
                    surface->bounds = {0,0,e.x,e.y};
                    if (auto panel = weak.lock()) panel->set_position({0,30,e.x,e.y});
                    surface->dispatch(65536);
                }, wui::event_type::internal);
            }
            if (!w->frame->init(bytes(title, len), {-1,-1,int(width),int(height)},
                                style,
                                [surface] { surface->closing = true; })) return nullptr;
            NSWindow *native = (__bridge NSWindow *)w->frame->context().native_window;
            if (resizable) {
                w->frame->set_min_size(width,height);
                native.maxSize = NSMakeSize(8192,8192);
            }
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

// All pictures belong to the single active window. Replace only after
// successful decoding or copying, before requesting a repaint.
static uint32_t picture_target(Window *w, uint32_t id) noexcept {
    if (!lui_ready(w) || w->surface->closing) return closed;
    return lui_model_store(w->surface->model.get(),15,id,0,0,0,0,"",0);
}

static uint32_t replace_picture(Window *w, uint32_t id, CGImageRef image) noexcept {
    if (!image) return backend;
    OwnedLuiImage owned(image,CGImageRelease);
    try {
        w->pictures.insert_or_assign(id,std::move(owned));
        w->surface->dispatch(65536);
        return 0;
    } catch (...) { return backend; }
}

extern "C" uint32_t lui_image(Window *w, uint32_t control, const char *p, uint32_t n) noexcept {
    @autoreleasepool {
        if (auto code=picture_target(w,control)) return code;
        NSString *path=[[NSString alloc] initWithBytes:p length:n encoding:NSUTF8StringEncoding];
        if (!path.length) return 1;
        NSURL *url=[NSURL fileURLWithPath:path];
        if (![NSFileManager.defaultManager fileExistsAtPath:url.path]) return 3;
        CGImageSourceRef src=CGImageSourceCreateWithURL((__bridge CFURLRef)url,nullptr);
        if (!src) return 1;
        NSString *type=(__bridge NSString *)CGImageSourceGetType(src);
        NSDictionary *info=CFBridgingRelease(CGImageSourceCopyPropertiesAtIndex(src,0,nullptr));
        auto width=[info[(__bridge NSString *)kCGImagePropertyPixelWidth] unsignedLongLongValue];
        auto height=[info[(__bridge NSString *)kCGImagePropertyPixelHeight] unsignedLongLongValue];
        if (!([type isEqualToString:@"public.png"] || [type isEqualToString:@"public.jpeg"]) ||
            !width || !height || width>8192 || height>8192 || width*height>16777216) {
            CFRelease(src);
            return 1;
        }
        NSDictionary *options=@{(__bridge NSString *)kCGImageSourceCreateThumbnailFromImageAlways:@YES,
                                (__bridge NSString *)kCGImageSourceCreateThumbnailWithTransform:@YES,
                                (__bridge NSString *)kCGImageSourceThumbnailMaxPixelSize:@8192,
                                (__bridge NSString *)kCGImageSourceShouldCacheImmediately:@YES};
        CGImageRef image=CGImageSourceCreateThumbnailAtIndex(src,0,(__bridge CFDictionaryRef)options);
        CFRelease(src);
        if (!image) return 1;
        return replace_picture(w,control,image);
    }
}

extern "C" uint32_t lui_frame(Window *w, uint32_t control, uint32_t width, uint32_t height,
                              uint32_t stride, const char *pixels, uint32_t length) noexcept {
    if (auto code=picture_target(w,control)) return code;
    if (!pixels || !width || !height || width>8192 || height>8192 || stride<width*4 ||
        stride%4 || length>67108864 || uint64_t(stride)*height!=length) return 1;
    auto data=CFDataCreate(nullptr,reinterpret_cast<const UInt8 *>(pixels),length);
    if (!data) return backend;
    auto provider=CGDataProviderCreateWithCFData(data);
    CFRelease(data);
    if (!provider) return backend;
    auto space=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CGImageRef image=space ? CGImageCreate(width,height,8,32,stride,space,
        kCGBitmapByteOrder32Little | kCGImageAlphaPremultipliedFirst,provider,nullptr,true,
        kCGRenderingIntentDefault) : nullptr;
    if (space) CGColorSpaceRelease(space);
    CGDataProviderRelease(provider);
    return replace_picture(w,control,image);
}

static CGImageRef picture(uint32_t control) noexcept {
    if (!active) return nullptr;
    auto it=active->pictures.find(control);
    return it==active->pictures.end() ? nullptr : it->second.get();
}

extern "C" uint32_t lui_image_size(wui::graphic *, uint32_t control) noexcept {
    auto image=picture(control);
    return image ? uint32_t(CGImageGetWidth(image)*65536+CGImageGetHeight(image)) : 0;
}

extern "C" uint32_t lui_blit(wui::graphic *g, uint32_t control, uint32_t x, uint32_t y,
                             uint32_t width, uint32_t height) noexcept {
    auto image=picture(control);
    if (!image) return backend;
    try {
        g->draw_native_image(image,{int(x),int(y),int(x+width),int(y+height)});
        return 0;
    } catch (...) { return backend; }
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

extern "C" uint32_t lui_place(Window *w, uint32_t kind, uint32_t id, uint32_t parent,
                              uint32_t width, uint32_t height, uint32_t pad, uint32_t gap,
                              uint32_t align, const char *p, uint32_t n) noexcept {
    @autoreleasepool {
        if (!lui_ready(w) || w->surface->closing) return closed;
        auto code = lui_model_place(w->surface->model.get(),kind,id,parent,width,height,pad,gap,align,p,n);
        if (code) return code;
        try {
            w->frame->redraw(w->surface->bounds);
            return 0;
        } catch (...) { return backend; }
    }
}

extern "C" uint32_t lui_choice(Window *w, uint32_t id, uint32_t parent, uint32_t x, uint32_t y,
                               uint32_t width, uint32_t height, uint32_t group, uint32_t checked,
                               const char *p, uint32_t n) noexcept {
    @autoreleasepool {
        if (!lui_ready(w) || w->surface->closing) return closed;
        auto code = lui_model_choice(w->surface->model.get(),id,parent,x,y,width,height,group,checked,p,n);
        if (!code) w->surface->dispatch(65536);
        return code;
    }
}

extern "C" uint32_t lui_state(Window *w, uint32_t id, uint32_t op) noexcept {
    if (!lui_ready(w) || w->surface->closing) return closed;
    auto code = lui_model_state(w->surface->model.get(),id,op);
    if (!code) w->surface->dispatch(65536);
    return code;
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

extern "C" uint32_t lui_list(Window *w, uint32_t id, uint32_t parent, uint32_t x, uint32_t y,
                             uint32_t width, uint32_t height, uint32_t count, uint32_t combo) noexcept {
    if (!lui_ready(w) || w->surface->closing) return closed;
    auto &s = *w->surface;
    auto code = lui_model_add_list(s.model.get(),id,parent,x,y,width,height,count,combo);
    if (!code) {
        if (!combo) s.has_lists = true;
        s.dispatch(65536);
    }
    return code;
}

extern "C" uint32_t lui_list_op(Window *w, uint32_t id, uint32_t op, uint32_t value,
                                const char *p, uint32_t n) noexcept {
    if (!lui_ready(w) || w->surface->closing) return closed;
    auto &s = *w->surface;
    auto code = lui_model_list_op(s.model.get(),id,op,value,p,n);
    if (!code) s.rows_updated = true;
    return code;
}

static uint32_t wait_event(Window *w, void *rows) noexcept {
    if (!lui_ready(w)) return failure;
    try {
        auto &events = *w->surface;
        if (events.has_lists && !rows) return failure;
        // Batch all row writes from one application turn into a single redraw.
        if (events.rows_updated) {
            events.rows_updated = false;
            events.dispatch(65536);
        }
        // The legacy reader skips edits left over from an opt-in wait.
        while (!events.changes && events.pending > 196608 && events.pending != failure)
            events.pop();
        while (!events.closing && !events.pending) {
            if (rows && lui_model_request(events.model.get(),rows)) return 65536;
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
                        } else if (event.keyCode == 53) {
                            events.key(15);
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

extern "C" uint32_t lui_wait(Window *w) noexcept { return wait_event(w,nullptr); }
extern "C" uint32_t lui_list_wait(Window *w, void *rows) noexcept { return wait_event(w,rows); }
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
