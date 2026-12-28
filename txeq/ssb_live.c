/* Serialized lab transport. Producer and consumer run on one emulated CPU.
   The DSP owns both filter histories. Only submit complete messages. */
extern float *export_cascade(void);
extern unsigned radio_revision(void);
extern int enabled(void);
typedef struct {unsigned seq,active,count; float c[41];} Message;
typedef struct {Message msg; float z[20],gain; unsigned hold;} Bank;
static Bank banks[2];
static Message pending;
static unsigned current,waiting,fade;
enum {FADE=960};
static int valid(const Message *m){
 if(m->count!=5&&m->count!=10)return 0;
 if(m->active>1 || !(m->c[0]>0 && m->c[0]<=1024))return 0;
 for(int i=1;i<=4*m->count;i++)if(!(m->c[i]>=-2 && m->c[i]<=2))return 0;
 for(int i=1;i<=4*m->count;i+=4){
  double a=m->c[i],b=m->c[i+1];
  if(a<=-1||a>=1||1-a-b<=0||1-a+b<=0)return 0;
 }
 return 1;
}
int submit_eq(const Message *m){
 if(!valid(m))return 0;
 pending=*m;
 waiting=1;
 return 1;
}
int publish_eq(void){
 extern int band_count(void);
 Message m; m.count=band_count();
 m.seq=radio_revision();m.active=enabled();
 float *c=export_cascade();
 for(int i=0;i<41;i++)m.c[i]=i<=4*m.count?c[i]:0;
 return submit_eq(&m);
}
static float run(Bank *b,float x){
 if(!b->msg.active)return x;
 float *c=b->msg.c;
 x*=c[0];
 for(int j=0;j<b->msg.count;j++){
  int i=1+j*4;
  float *z=b->z+2*j;
  float v=x+c[i]*z[0]+c[i+1]*z[1];
  x=v+c[i+2]*z[0]+c[i+3]*z[1];
  z[0]=z[1];z[1]=v;
 }
 // Sample-peak limiter, 48 kHz. Keep each crossfade branch independent
 // so bypass is transparent even after a sustained overload.
 float peak=x<0?-x:x;
 if(b->hold)b->hold--;
 else{
  b->gain+=(1.f-b->gain)*(1.f/4800.f);
  if(b->gain>.9998f)b->gain=1.f;
 }
 // Check the actual gain used for this sample, including release.
 if(peak*b->gain>.89f)b->gain=.89f/peak;
 if(peak*b->gain>=.889f)b->hold=1200;
 return x*b->gain;
}
unsigned applied_eq(void){return banks[current].msg.seq;}
void process_ssb4(float *samples){
 if(!fade && waiting){
  Bank *next=&banks[current^1];
  next->msg=pending;
  next->gain=1.f;next->hold=0;
  for(int i=0;i<20;i++)next->z[i]=0;
  fade=FADE;waiting=0;
 }
 for(int i=0;i<4;i++){
  float x=samples[i],y=run(&banks[current],x);
  if(fade){
   float v=run(&banks[current^1],x);
   y+=(v-y)*((FADE-fade+1)*(1.f/FADE));
   if(!--fade)current^=1;
  }
  samples[i]=y>1?1:y< -1?-1:y;
 }
}
void __aeabi_memcpy4(void *dst,const void *src,unsigned n){
 volatile unsigned char *d=dst;
 const unsigned char *s=src;
 while(n--)*d++=*s++;
}

/* Offline link adapter. Separate CPU instances exchange complete byte frames.
 * No IC-705 bus address or radio command ID is assumed here. */
typedef struct {Message msg; unsigned crc;} Frame;
static unsigned frame_crc(const Message *m){
 const unsigned char *p=(const unsigned char *)m;
 unsigned c=~0u;
 for(unsigned i=0;i<sizeof(*m);i++){
  c^=p[i];
  for(int j=0;j<8;j++)c=(c>>1)^((0u-(c&1))&0xedb88320u);
 }
 return ~c;
}
int read_eq_frame(Frame *out,unsigned capacity){
 if(!out||capacity<sizeof(Frame)||!valid(&pending))return 0;
 out->msg=pending;
 out->crc=frame_crc(&out->msg);
 return sizeof(Frame);
}
static unsigned received,have_frame;
int receive_eq_frame(const Frame *frame,unsigned size){
 if(!frame||size!=sizeof(Frame)||frame->crc!=frame_crc(&frame->msg))return 0;
 unsigned delta=frame->msg.seq-received;
 if(have_frame && (!delta||delta>=0x80000000u))return 0;
 if(!submit_eq(&frame->msg))return 0;
 received=frame->msg.seq;
 have_frame=1;
 return 1;
}
int export_dm_bank(unsigned *out,unsigned words){
 if(!out||words<65||fade)return 0;
 Bank *b=&banks[current];
 if(!valid(&b->msg))return 0;
 union {float f;unsigned u;} v;
 out[0]=b->msg.count;
 v.f=b->msg.c[0];out[1]=v.u;
 out[2]=0xc2424;out[3]=0xc244c;
 for(int i=0;i<40;i++){v.f=b->msg.c[i+1];out[4+i]=v.u;}
 for(int i=0;i<20;i++){v.f=b->z[i];out[44+i]=v.u;}
 out[64]=b->msg.active;
 return 65;
}
void __aeabi_memcpy8(void *d,const void *s,unsigned n){__aeabi_memcpy4(d,s,n);}
/* Matched receiver in the limited DSP image only. */
int queue_eq_part(unsigned expected,unsigned first,unsigned count){
 volatile unsigned char *ring=(volatile unsigned char *)0x20498b30;
 if(!count||count>45||first>90-count||pending.seq!=expected)return 0;
 // The native producer appends behind outstanding DSP traffic. Leave
 // headroom for radio controls and let the native IRQ handler drain it.
 unsigned head=ring[0],tail=ring[1];
 if(head>=74||tail>=74)return 0;
 unsigned used=head>=tail?head-tail:74+head-tail;
 if(used+count>49)return 0;
 Frame frame;
 if(!read_eq_frame(&frame,sizeof frame)||frame.msg.seq!=expected)return 0;
 const unsigned char *p=(const unsigned char *)&frame;
 void (*enqueue)(unsigned)=(void (*)(unsigned))0x20118dc0;
 for(unsigned i=first;i<first+count;i++)
  enqueue(0xfe000000u|(i<<16)|p[2*i]|((unsigned)p[2*i+1]<<8));
 return count;
}
#ifdef EQ_VIRTUAL_BUS
int lab_queue_eq(unsigned expected,unsigned first){
 return first==0||first==45?queue_eq_part(expected,first,45):0;
}
#endif
