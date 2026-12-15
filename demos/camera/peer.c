// Fixed peer slots. Only the Liza event loop touches peer objects. Library
// callbacks signal by ID, never by a pointer to a potentially recycled slot.
#include <rtc/rtc.h>
#include <openssl/rand.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#include <time.h>

enum { MAX_PEERS=8 };
enum { EMPTY, PREPARING, RESERVED, CONNECTING, OPEN };
typedef struct {
    int pc, track, control, phase;
    uint64_t deadline, order;
    char token[33];
    atomic_int gathering, connection, channel;
} Peer;
static Peer peers[MAX_PEERS];
static int next = -1;
static uint64_t serial;
static char offer[4096];
static size_t length;

static uint64_t now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec*1000 + t.tv_nsec/1000000;
}
static void signal_id(atomic_int *target, int id) {
    // A delayed callback from another generation cannot clear a new ID.
    int expected=id+1;
    atomic_compare_exchange_strong(target, &expected, 0);
}
static void gathering(int id, rtcGatheringState state, void *ptr) {
    if (ptr && state==RTC_GATHERING_COMPLETE) signal_id(&((Peer*)ptr)->gathering,id);
}
static void changed(int id, rtcState state, void *ptr) {
    if (ptr && (state==RTC_FAILED || state==RTC_CLOSED || state==RTC_DISCONNECTED))
        signal_id(&((Peer*)ptr)->connection,id);
}
static void message(int id, const char *data, int size, void *ptr) {
    if (ptr && size<0 && !strcmp(data,"stop")) signal_id(&((Peer*)ptr)->channel,id);
}
uint32_t camera_drop(uint32_t slot) {
    if (slot>=MAX_PEERS) return 0;
    Peer *p=&peers[slot];
    if (!p->phase) return 0;
    if (next==(int)slot) {next=-1; length=0;}
    if (p->pc>=0) rtcClosePeerConnection(p->pc);
    if (p->track>=0) rtcDeleteTrack(p->track);
    if (p->control>=0) rtcDeleteDataChannel(p->control);
    if (p->pc>=0) rtcDeletePeerConnection(p->pc);
    p->phase=0;
    return 1u<<slot;
}
uint32_t camera_close(void) {
    for (unsigned i=0;i<MAX_PEERS;i++) camera_drop(i);
    return 0;
}
static int prepare(Peer *p) {
    unsigned char random[16];
    if (RAND_bytes(random,sizeof random)!=1) return 0;
    for (unsigned i=0;i<32;i++)
        p->token[i]="0123456789abcdef"[(random[i/2]>>(i%2*4))&15];
    p->track=p->control=-1;
    p->phase=PREPARING;
    p->deadline=now_ms()+3000;
    rtcConfiguration config={.disableAutoNegotiation=true,.maxMessageSize=1024};
    p->pc=rtcCreatePeerConnection(&config);
    if (p->pc<0) return 0;
    atomic_store(&p->gathering,p->pc+1);
    atomic_store(&p->connection,p->pc+1);
    rtcSetUserPointer(p->pc,p);
    if (rtcSetGatheringStateChangeCallback(p->pc,gathering)<0 ||
        rtcSetStateChangeCallback(p->pc,changed)<0) return 0;
    rtcTrackInit video={.direction=RTC_DIRECTION_SENDONLY,.codec=RTC_CODEC_H264,
        .payloadType=102,.ssrc=12345,.mid="video",.name="camera",
        .msid="camera",.trackId="h264",
        .profile="profile-level-id=42e01f;packetization-mode=1;level-asymmetry-allowed=1"};
    p->track=rtcAddTrackEx(p->pc,&video);
    p->control=rtcCreateDataChannel(p->pc,"control");
    if (p->track<0 || p->control<0) return 0;
    atomic_store(&p->channel,p->control+1);
    rtcSetUserPointer(p->control,p);
    return rtcSetMessageCallback(p->control,message)==0 && rtcSetLocalDescription(p->pc,"offer")==0;
}
// Gather the next offer asynchronously. No sleep in the media loop.
uint32_t camera_offer(uint32_t limit) {
    if (limit>MAX_PEERS) return 0;
    if (next<0) {
        for (unsigned i=0;i<limit;i++) if (!peers[i].phase) {
            if (!prepare(&peers[i])) {camera_drop(i);return 0;}
            next=(int)i;
            break;
        }
    }
    if (next<0) return 0;
    Peer *p=&peers[next];
    if (atomic_load(&p->gathering)) return 0;
    if (!length) {
        if (rtcGetLocalDescription(p->pc,offer,sizeof offer)<=0) {camera_drop(next);return 0;}
        length=strlen(offer);
        p->deadline=0;
    }
    return (uint32_t)length+32;
}
uint32_t camera_octet(uint32_t i) {
    if (next<0 || i>=length+32) return 0;
    return (uint8_t)(i<32 ? peers[next].token[i] : offer[i-32]);
}
uint32_t camera_reserve(void) {
    if (next<0 || !length) return 0;
    Peer *p=&peers[next];
    p->phase=RESERVED;
    p->deadline=now_ms()+15000;
    p->order=++serial;
    next=-1;
    length=0;
    return 1;
}
uint32_t camera_answer(const uint8_t *data,uint32_t size) {
    char answer[8193];
    if (size<=32 || size>8192 || memchr(data,0,size)) return 0;
    for (unsigned i=0;i<MAX_PEERS;i++) {
        Peer *p=&peers[i];
        if (p->phase!=RESERVED || memcmp(data,p->token,32)) continue;
        memcpy(answer,data+32,size-32);
        answer[size-32]=0;
        if (now_ms()>=p->deadline || rtcSetRemoteDescription(p->pc,answer,"answer")<0) {
            camera_drop(i);
            return 0;
        }
        p->phase=CONNECTING;
        p->deadline=now_ms()+10000;
        return 1;
    }
    return 0;
}
uint32_t camera_state(void) {
    uint32_t mask=0;
    uint64_t now=now_ms();
    for (unsigned i=0;i<MAX_PEERS;i++) {
        Peer *p=&peers[i];
        if (!p->phase) continue;
        if (!atomic_load(&p->connection) || !atomic_load(&p->channel) ||
            (p->deadline && now>=p->deadline) || rtcIsClosed(p->track)) {
            camera_drop(i);
            continue;
        }
        if (p->phase==CONNECTING && rtcIsOpen(p->track)) {
            p->phase=OPEN;
            p->deadline=0;
        }
        if (p->phase==OPEN) mask|=1u<<i;
    }
    return mask;
}
uint32_t camera_count(void) {
    uint32_t n=0;
    for (unsigned i=0;i<MAX_PEERS;i++) if (peers[i].phase>=RESERVED) n++;
    return n;
}
uint32_t camera_shed(uint32_t mask) {
    int newest=-1;
    for (unsigned i=0;i<MAX_PEERS;i++) if ((mask&(1u<<i)) && peers[i].phase==OPEN &&
        (newest<0 || peers[i].order>peers[newest].order)) newest=(int)i;
    return newest<0 ? 0 : camera_drop(newest);
}
uint32_t camera_send(uint32_t slot,const uint8_t *data,uint32_t size) {
    return slot<MAX_PEERS && peers[slot].phase==OPEN && size>=12 && size<=4096 &&
           rtcSendMessage(peers[slot].track,(const char*)data,(int)size)>=0;
}
