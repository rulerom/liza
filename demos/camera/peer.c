// One peer, owned by the demo's event loop. Callbacks never enter Liza.
#include <rtc/rtc.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#include <time.h>

static int pc = -1, track = -1, control = -1;
static atomic_int gathered = -1, stopped = -1, failed = -1;
static char offer[4096];
static size_t length;

static void gathering(int id, rtcGatheringState state, void *unused) {
    if (state == RTC_GATHERING_COMPLETE) atomic_store(&gathered, id);
}
static void changed(int id, rtcState state, void *unused) {
    if (state == RTC_FAILED || state == RTC_CLOSED || state == RTC_DISCONNECTED)
        atomic_store(&failed, id);
}
static void message(int id, const char *data, int size, void *unused) {
    if (size < 0 && !strcmp(data, "stop")) atomic_store(&stopped, id);
}
uint32_t camera_close(void) {
    if (pc >= 0) rtcClosePeerConnection(pc);
    if (track >= 0) rtcDeleteTrack(track);
    if (control >= 0) rtcDeleteDataChannel(control);
    if (pc >= 0) rtcDeletePeerConnection(pc);
    pc = track = control = -1;
    length = 0;
    return 0;
}
uint32_t camera_offer(void) {
    camera_close();
    rtcConfiguration config = {.disableAutoNegotiation=true, .maxMessageSize=1024};
    pc = rtcCreatePeerConnection(&config);
    if (pc < 0 || rtcSetGatheringStateChangeCallback(pc, gathering) < 0 ||
        rtcSetStateChangeCallback(pc, changed) < 0) goto error;
    rtcTrackInit video = {.direction=RTC_DIRECTION_SENDONLY, .codec=RTC_CODEC_H264,
        .payloadType=102, .ssrc=12345, .mid="video", .name="camera",
        .msid="camera", .trackId="h264",
        .profile="profile-level-id=42e01f;packetization-mode=1;level-asymmetry-allowed=1"};
    track = rtcAddTrackEx(pc, &video);
    control = rtcCreateDataChannel(pc, "control");
    if (track < 0 || control < 0 || rtcSetMessageCallback(control, message) < 0 ||
        rtcSetLocalDescription(pc, "offer") < 0) goto error;
    // Host candidates only. Bound the wait for non-trickle ICE.
    for (int i=0; i<200 && atomic_load(&gathered)!=pc; ++i)
        nanosleep(&(struct timespec){0,10000000}, NULL);
    if (atomic_load(&gathered)!=pc ||
        rtcGetLocalDescription(pc, offer, sizeof offer) <= 0) goto error;
    length = strlen(offer);
    return (uint32_t)length;
error:
    return camera_close();
}
uint32_t camera_octet(uint32_t i) {
    return i < length ? (uint8_t)offer[i] : 0;
}
uint32_t camera_answer(const uint8_t *data, uint32_t size) {
    char answer[8193];
    if (pc < 0 || !size || size >= sizeof answer || memchr(data,0,size)) return 0;
    memcpy(answer,data,size);
    answer[size]=0;
    return rtcSetRemoteDescription(pc, answer, "answer")==0;
}
uint32_t camera_state(void) {
    if (pc < 0 || atomic_load(&failed)==pc || atomic_load(&stopped)==control ||
        rtcIsClosed(track)) return 2;
    return rtcIsOpen(track) ? 1 : 0;
}
uint32_t camera_send(const uint8_t *data, uint32_t size) {
    return track >= 0 && size >= 12 && size <= 4096 &&
           rtcSendMessage(track, (const char *)data, (int)size) >= 0;
}
