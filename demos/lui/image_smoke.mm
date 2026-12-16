#define lui_wait host_wait
#define lui_blit host_blit
#include "wui.mm"
#undef lui_wait
#undef lui_blit
#include <cassert>
#include <cstdio>

static unsigned step, left, top, drawn_width, high;
extern "C" uint32_t lui_blit(wui::graphic *g, uint32_t control, uint32_t x, uint32_t y,
                             uint32_t width, uint32_t height) noexcept {
    assert(control==1);
    left=x; top=y; drawn_width=width; high=height;
    return host_blit(g,control,x,y,width,height);
}

static void check_jpeg(Window *w) {
    NSString *path=[NSTemporaryDirectory() stringByAppendingPathComponent:NSUUID.UUID.UUIDString];
    auto dst=CGImageDestinationCreateWithURL((__bridge CFURLRef)[NSURL fileURLWithPath:path],
                                              CFSTR("public.jpeg"),1,nullptr);
    assert(dst);
    CGImageDestinationAddImage(dst,picture(1),nullptr);
    assert(CGImageDestinationFinalize(dst));
    CFRelease(dst);
    auto code=lui_image(w,1,path.UTF8String,uint32_t([path lengthOfBytesUsingEncoding:NSUTF8StringEncoding]));
    assert([NSFileManager.defaultManager removeItemAtPath:path error:nil]);
    assert(!code && CGImageGetWidth(picture(1))==640);
}

extern "C" uint32_t lui_wait(Window *w) noexcept {
    @autoreleasepool {
        auto &s=*w->surface;
        auto click=[&](unsigned x) { s.pointer(1,x,450); s.pointer(2,x,450); };
        auto draw=[&](unsigned x,unsigned y,unsigned width,unsigned height) {
            NSView *view=(__bridge NSView *)w->frame->context().native_view;
            drawn_width=0;
            auto rep=[view bitmapImageRepForCachingDisplayInRect:view.bounds];
            [view cacheDisplayInRect:view.bounds toBitmapImageRep:rep];
            assert(left==x && top==y && drawn_width==width && high==height && !s.pending);
        };
        switch (++step) {
            case 1: {
                assert(CGImageGetWidth(picture(1))==1200);
                draw(24,66,640,336);
                assert(lui_update(w,1,"bad",3)==1);
                assert(lui_model_resize(s.model.get(),888,500)==0);
                draw(101,54,685,360);
                assert(lui_model_resize(s.model.get(),688,500)==0);
                click(240);
                break;
            }
            case 2: {
                draw(164,54,360,360);
                check_jpeg(w);
                auto before=picture(1);
                assert(lui_image(w,1,"missing.png",11)==3);
                assert(lui_image(w,1,"demos/lui/lui.liza",18)==1);
                char data[8]={1,2,3,4,0,0,0,0};
                assert(lui_frame(w,1,1,1,4,data,3)==1);
                assert(lui_frame(w,1,1,1,2,data,2)==1);
                assert(lui_frame(w,1,1,2,0x80000000,data,0)==1);
                assert(lui_frame(w,2,1,1,4,data,4)==1);
                assert(lui_frame(w,66,1,1,4,data,4)==3);
                assert(picture(1)==before);
                assert(!lui_frame(w,1,1,1,8,data,8));
                data[0]=0;
                auto copy=CGDataProviderCopyData(CGImageGetDataProvider(picture(1)));
                assert(copy && CFDataGetBytePtr(copy)[0]==1);
                CFRelease(copy);
                click(400);
                break;
            }
            case 3: case 4: {
                draw(24,54,640,360);
                assert(CGImageGetBytesPerRow(picture(1))==644);
                auto copy=CGDataProviderCopyData(CGImageGetDataProvider(picture(1)));
                assert(copy && CFDataGetLength(copy)==57960);
                auto p=CFDataGetBytePtr(copy);
                assert(p[0]==96 && p[1]==(step==3 ? 32 : 40) && p[2]==32 && p[3]==255 && p[644]==97);
                CFRelease(copy);
                assert(w->pictures.size()==1);
                click(step==3 ? 400 : 70);
                break;
            }
            case 5:
                draw(24,66,640,336);
                click(580);
                std::puts("LUI Picture: PNG/JPEG, aspect fit, resize, BGRA stride, ownership, replacement");
                break;
            default: std::abort();
        }
        assert(s.pending && s.pending!=failure);
        return host_wait(w);
    }
}
