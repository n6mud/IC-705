/* Mono TX only. Serialize edits and filtering between audio blocks. */
#ifdef __wasm__
#define HOST(name) __attribute__((import_module("env"),import_name(#name)))
#else
#define HOST(name)
#endif
extern double HOST(pow) eqpow(double,double);
extern double HOST(sin) eqsin(double);
extern double HOST(cos) eqcos(double);
extern double HOST(log) eqlog(double);
#define pow eqpow
#define cos eqcos
#define sin eqsin
#define log eqlog
static const int default_hz[10]={70,160,320,2400,5000,100,500,800,1250,3200};
static int hz[10]={70,160,320,2400,5000,100,500,800,1250,3200};
static int g[10],q[10]={10,10,10,10,10,10,10,10,10,10},sel,on=1,drag=-1,start,initial,scale=6,sc;
// Both profiles use half-dB steps.
static const int zeus[10][3]={{46,0,38},{50,8,60},{105,3,60},{160,-26,20},{320,-6,20},{520,-4,20},{1600,12,10},{3200,8,20},{4500,10,20},{6000,10,10}};
static int other[10][3],initialized,count=5;
static void update(int);
void reset_eq(void);
int band_count(void){return count;}
void set_bands(int n){
 if(n!=5&&n!=10)return;
 if(count==n)return;
 count=n;drag=-1;
 for(int i=0;i<10;i++){
  int f=hz[i],v=g[i],width=q[i];
  hz[i]=other[i][0];g[i]=other[i][1];q[i]=other[i][2];
  other[i][0]=f;other[i][1]=v;other[i][2]=width;
  if(initialized)update(i);
 }
 if(!initialized){initialized=1;reset_eq();}
 if(sel>=n)sel=0;
}
// Profile access for the settings adapter. Reading must not switch the UI.
int profile_field(int bands,int i,int field){
 if(bands==count)return field==0?hz[i]:field==1?g[i]:q[i];
 return initialized?other[i][field]:zeus[i][field];
}
void restore_other(int i,int f,int gain_steps,int width){
 initialized=1;
 other[i][0]=f;other[i][1]=gain_steps;other[i][2]=width;
}
static double rate=48000;
typedef struct { double b0,b1,b2,a1,a2,z1,z2; } Section;
static Section s[10];
static int clamp(int x,int l,int r){return x<l?l:x>r?r:x;}
int frequency(int i){return hz[clamp(i,0,9)];}
int gain(int i){return g[clamp(i,0,9)];}
double gain_db(int i){return gain(i)*.5;}
int quality(int i){return q[clamp(i,0,9)];}
int enabled(void){return on;}
int selected(void){return sel;}
/* Q in tenths. Zero maps to 0.05 to keep coefficients finite. */
static void update(int i){
 double w=6.283185307179586*hz[i]/rate,A=pow(10.,gain_db(i)/40.);
 if(hz[i]*2>=rate){s[i]=(Section){1};return;}
 double alpha=sin(w)/(q[i]?q[i]*.2:.1),k=1/(1+alpha/A);
 s[i]=(Section){(1+alpha*A)*k,-2*cos(w)*k,(1-alpha*A)*k,-2*cos(w)*k,(1-alpha/A)*k,0,0};
}
int configure(int fs){
 if(fs<12000||fs>192000)return 0;
 rate=fs;for(int i=0;i<10;i++)update(i);return 1;
}
void edit(int i,int db,int q10){
 if(i<0||i>=10)return;
 g[i]=clamp(db,-36,36);q[i]=clamp(q10,0,100);update(i);
}
void set_frequency(int i,int value){
 if(i<0||i>=10)return;
 hz[i]=clamp(value,40,6000);update(i);
}
void bypass(int v){on=!v;for(int i=0;i<count;i++)s[i].z1=s[i].z2=0;}
void reset_eq(void){for(int i=0;i<count;i++){if(count==10){hz[i]=zeus[i][0];edit(i,zeus[i][1],zeus[i][2]);}else{hz[i]=default_hz[i];edit(i,0,10);}}}
double tx_sample(double x){
 if(on)for(int i=0;i<count;i++)if(g[i]){
  Section *b=s+i;
  double y=b->b0*x+b->z1;
  b->z1=b->b1*x-b->a1*y+b->z2;b->z2=b->b2*x-b->a2*y;x=y;
 }
 return x;
}
double response(double f,int only){
 double w=6.283185307179586*f/rate,c=cos(w),d=sin(w),c2=2*c*c-1,d2=2*c*d,p=1;
 for(int i=0;i<count;i++)if(g[i]&&(only<0||only==i)){
  Section *b=s+i;
  double x=b->b0+b->b1*c+b->b2*c2,y=b->b1*d+b->b2*d2;
  double a=1+b->a1*c+b->a2*c2,t=b->a1*d+b->a2*d2;
  p*=(x*x+y*y)/(a*a+t*t);
 }
 return 4.342944819032518*log(p);
}
int xband(int i){return 32+(int)(434*log(frequency(i)/40.)/log(200.)+.5);}
double xfreq(int x){return 40*pow(200.,(clamp(x,32,466)-32)/434.);}
int graph_scale(void){
 double peak=0;
 for(int x=32;x<=466;x++){double v=response(xfreq(x),-1);if(v<0)v=-v;if(v>peak)peak=v;}
 scale=peak>18?30:peak>12?18:peak>6.01?12:6;
 return scale;
}
void move_touch(int x,int y){
 if(drag==0){
  int d=(start-y)*sc*2;
  int v=clamp(initial+(d+(d<0?-25:25))/50,-36,36);
  if(g[sel]!=v)edit(sel,v,q[sel]);
 }else if(drag==2){
  set_frequency(sel,initial+(x-start)*10);
 }else if(drag==1){
  int v=clamp(initial+x-start,0,100);
  if(v!=q[sel])edit(sel,g[sel],v);
 }
}
void release_touch(void){drag=-1;}
void touch(int x,int y){
 drag=-1;
 if(x<0||x>=480||y<0||y>=272)return;
 if(y<40){if(x>=367)bypass(on);else if(x>=275)reset_eq();else if(x>=220)set_bands(15-count);else if(x>=110){drag=2;start=x;initial=hz[sel];}return;}
 if(y<156){
  int best=500;
  for(int i=0;i<count;i++){int d=x-xband(i);if(d<0)d=-d;if(d<best){best=d;sel=i;}}
  drag=0;start=y;sc=scale;initial=g[sel];return;
 }
 if(y<210){sel=count==5?x/96:x/48;return;}
 if(x<60|| (x>=180&&x<240))edit(sel,g[sel]+(x<60?-1:1),q[sel]);
 else if(x>=240&&x<300)edit(sel,g[sel],q[sel]-1);
 else if(x>=420)edit(sel,g[sel],q[sel]+1);
 else if(x>=300){drag=1;start=x;initial=q[sel];}
 else edit(sel,0,q[sel]);
}

#include "panel.h"
/* Candidate SHARC coefficient layout from the unmodified cascade loop.
   Only exports numeric data. Does not assign hardware addresses. */
static float cascade[41];
float *export_cascade(void){
 double total=1;
 for(int i=0;i<count;i++){
  Section *v=s+i;
  int k=1+4*i;
  if(!on||!g[i]){for(int j=0;j<4;j++)cascade[k+j]=0;continue;}
  total*=v->b0;
  cascade[k]=-v->a2;cascade[k+1]=-v->a1;
  cascade[k+2]=v->b2/v->b0;cascade[k+3]=v->b1/v->b0;
 }
 cascade[0]=total;return cascade;
}
