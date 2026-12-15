// Compile with the same libdatachannel and OpenSSL paths as the camera demo.
// Only the transport is substituted. Drive the real cache and feedback path.
#include <rtc/rtc.h>
#include <assert.h>
#include <string.h>
static int received, sent, destination;
static unsigned char rtcp[]={
    0x80,201,0,1, 0,0,0,1, // receiver report
    0x81,205,0,3, 0,0,0,1, 0,0,48,57, 255,255,0,1 // PID 65535, BLP 0
};
static int receive_test(int id,char *bytes,int *size) {
    if (id!=11 || !received) return -1;
    received=0;
    assert(*size>=(int)sizeof rtcp);
    memcpy(bytes,rtcp,sizeof rtcp);
    *size=sizeof rtcp;
    return 0;
}
static int send_test(int id,const char *bytes,int size) {
    assert(size==12 && (unsigned char)bytes[0]==128);
    destination=id;
    sent++;
    return 0;
}
#define rtcReceiveMessage receive_test
#define rtcSendMessage send_test
#include "../../demos/camera/peer.c"

int main(void) {
    peers[0].phase=peers[1].phase=OPEN;
    peers[0].track=10;
    peers[1].track=11;
    uint8_t packet[12]={128,102,255,255};
    assert(camera_send(0,packet,12) && camera_send(1,packet,12));
    packet[2]=packet[3]=0;
    assert(camera_send(1,packet,12));
    assert(sent==3);
    feedback(1,rtcp,sizeof rtcp-1);
    assert(!camera_repair(1000));
    rtcp[19]=58;
    received=1;
    assert(!camera_repair(1000));
    rtcp[19]=57;
    received=1;
    assert(!camera_repair(75));
    assert(camera_repair(76)==76 && destination==11);
    assert(camera_repair(76)==76 && destination==11);
    received=1;
    assert(!camera_repair(1000) && sent==5);
    feedback(0,rtcp,sizeof rtcp);
    assert(camera_repair(1000)==76 && destination==10);
    assert(!camera_repair(1000) && sent==6);
    return 0;
}
