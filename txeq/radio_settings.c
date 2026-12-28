/* Shared settings adapter. Native menu backing words; no radio I/O or flash writes.
 * Link and address allocation in native_settings_lab.py are emulator-only.
 * Gain uses the stock tone widget encoding: 0..72 represents -18..+18 dB.
 */
extern int configure(int);
extern void set_frequency(int,int);
extern void edit(int,int,int);
extern void bypass(int);
unsigned short radio_values[31]={0,70,36,10,160,36,10,320,36,10,2400,36,10,5000,36,10,100,36,10,500,36,10,800,36,10,1250,36,10,3200,36,10};
extern int band_count(void);
extern void set_bands(int);
static unsigned revision;
extern int publish_eq(void);
int radio_changed(void){
 if(radio_values[0]>1)return 0;
 for(int i=0;i<10;i++){
  int k=1+i*3;
  if(radio_values[k]<40||radio_values[k]>(6000)||radio_values[k+1]>72||radio_values[k+2]>100)return 0;
 }
 for(int i=0;i<10;i++){
  int k=1+i*3;
  set_frequency(i,radio_values[k]);edit(i,radio_values[k+1]-36,radio_values[k+2]);
 }
 bypass(!radio_values[0]);revision++;return publish_eq();
}
static unsigned initialized;
int radio_init(void){
 if(initialized)return 1;
 if(!configure(48000)||!radio_changed())return 0;
 initialized=1;
 return 1;
}
unsigned radio_revision(void){return revision;}
/* Copy-out/copy-in of a versioned 70-byte record. The real storage provider is
 * deliberately not supplied until native persistence has been verified.
 * CRC-16/CCITT catches corrupt records; restore is all-or-nothing.
 */
static unsigned short crc(const unsigned char *p,int length){
 unsigned c=0xffff;
 for(int i=0;i<length;i++){c^=(unsigned)p[i]<<8;for(int j=0;j<8;j++)c=(c&0x8000)?(c<<1)^0x1021:c<<1;}
 return (unsigned short)c;
}
int radio_save(unsigned char *p){
 if(!p)return 0;
 p[0]='T';p[1]='E';p[2]='Q';p[3]=5;p[4]=31;p[5]=band_count();
 for(int i=0;i<31;i++){p[6+2*i]=radio_values[i];p[7+2*i]=radio_values[i]>>8;}
 unsigned c=crc(p,68);p[68]=c;p[69]=c>>8;return 70;
}
// Version 4 keeps the five and ten band profiles together. One enable flag.
extern int profile_field(int,int,int);
extern void restore_other(int,int,int,int);
int save_profiles(unsigned char *p,int capacity){
 if(!p||capacity<100)return 0;
 p[0]='T';p[1]='E';p[2]='Q';p[3]=5;p[4]=45;p[5]=band_count();
 p[6]=radio_values[0];p[7]=0;
 for(int j=0;j<45;j++){
  int bands=j<15?5:10;
  int v=profile_field(bands,(j<15?j:j-15)/3,j%3);
  if(j%3==1)v+=36;
  p[8+j*2]=v;p[9+j*2]=v>>8;
 }
 unsigned c=crc(p,98);p[98]=c;p[99]=c>>8;
 return 100;
}
static int load_profiles(const unsigned char *p){
 if(p[0]!='T'||p[1]!='E'||p[2]!='Q'||(p[3]<4||p[3]>6)||p[4]!=45||
    (p[5]!=5&&p[5]!=10)||p[6]>1||p[7]>(p[3]==6?1:0)||crc(p,98)!=(p[98]|p[99]<<8))return 0;
 unsigned short a[45];
 for(int j=0;j<45;j++){
  int v=p[8+j*2]|p[9+j*2]<<8;
  if(j%3==0?(v<40||v>6000):j%3==1?v>(p[3]>=5?72:j<15?10:38):v>100)return 0;
  if(j%3==1&&p[3]==4)v=j<15?2*v+26:v+10;
  a[j]=v;
 }
 int n=p[5];
 set_bands(n);
 radio_values[0]=p[6];
 for(int i=0;i<30;i++)radio_values[1+i]=i<3*n?a[(n==5?0:15)+i]:(i%3==0?100:i%3==1?36:10);
 for(int i=0;i<15-n;i++){
  int j=(n==5?15:0)+3*i;
  restore_other(i,a[j],a[j+1]-36,a[j+2]);
 }
 return radio_changed();
}
int radio_restore(const unsigned char *p,int size){
 if(p&&size==100)return load_profiles(p);
 if(!p||(size!=40&&size!=70)||p[0]!='T'||p[1]!='E'||p[2]!='Q'||crc(p,size-2)!=(p[size-2]|p[size-1]<<8))return 0;
 if(size==40?(p[3]!=1||p[4]!=16||p[5]):((p[3]!=2&&p[3]!=3&&p[3]!=5)||p[4]!=31||(p[5]!=5&&p[5]!=10)))return 0;
 unsigned short candidate[31];
 for(int i=0;i<31;i++)candidate[i]=radio_values[i];
 for(int i=0;i<p[4];i++)candidate[i]=p[6+2*i]|p[7+2*i]<<8;
 int ten=size==70&&p[5]==10;
 if(candidate[0]>1)return 0;
 for(int i=0;i<(p[4]-1)/3;i++){int k=1+3*i;if(candidate[k]<40||candidate[k]>(6000)||candidate[k+1]>(p[3]==5?72:ten&&p[3]==3?38:10)||candidate[k+2]>100)return 0;}
 if(p[3]!=5)for(int i=2;i<p[4];i+=3)candidate[i]=ten&&p[3]==3?candidate[i]+10:2*candidate[i]+26;
 for(int i=0;i<31;i++)radio_values[i]=candidate[i];
 set_bands(size==40?5:p[5]);
 return radio_changed();
}
/* ARM lab bridge. The UI thread serializes touch, encoder and settings edits. */
extern int selected(void),enabled(void),frequency(int),gain(int),quality(int);
extern void touch(int,int),move_touch(int,int),release_touch(void),render(void);
static int focus=1,held,opened;
static const unsigned short area[]={1,0,479,0,271};
const unsigned short *const panel_areas[]={area};
extern int stock_touch_map(void),route_hit(int,int);
static unsigned panel_screen(void){
 // Screen context is unaligned.
 volatile unsigned char *id=(volatile unsigned char *)0x203e84c9;
 return id[0]+256*id[1];
}
static int panel_active(void){
#ifdef EQ_MODAL_PANEL
 return opened;
#else
 if(!opened)return 0;
 unsigned screen=panel_screen();
#ifdef EQ_LIVE_PANEL
 // The radio may unwind the native Settings stack to the main view
 // on key-down. Keep ownership of the editor only on these two views.
 if(screen==0)return 1;
#endif
 return screen==362;
#endif
}
int panel_touch_map(void){
 return panel_active()?52:stock_touch_map();
}


extern void prepare(void);
extern void rect(int,int,int,int,int,int);
extern void line(int,int,int,int,int,int);

void panel_prepare(void){
#ifdef EQ_LIVE_PANEL
 if(opened)return;
#endif
 if(!radio_init()){opened=0;return;}
 prepare();
 opened=1;
}
int eq_storage_flush(void);
void panel_close(void){
 eq_storage_flush();
 held=opened=0;
 release_touch();
}
void panel_draw(void){
 if(!opened)return;
 render();
#ifdef EQ_LIVE_PANEL
 rect(0,0,42,39,0x20354e,0);
 line(13,11,29,27,0xffae44,3);
 line(13,27,29,11,0xffae44,3);
#endif
 int x=focus==0?122:focus==1?75:315;
 int y=focus==0?36:267;
 line(x,y,x+90,y,0xffae44,2);
}
static void commit(int old){
 int changed=old!=band_count();
 for(int k=0;k<31;k++){
  int i=(k-1)/3;
  int v=!k?enabled():k%3==1?frequency(i):k%3==2?gain(i)+36:quality(i);
  if(radio_values[k]!=v){radio_values[k]=v;changed=1;}
 }
 if(changed){revision++;publish_eq();}
}
int panel_input(int phase,int x,int y){
 if(!panel_active())return 0;
 if(phase==2){held=0;release_touch();return 1;}
 if(x<0||x>=480||y<0||y>=272||route_hit(x,y)!=1){held=0;release_touch();return 0;}
 int old=band_count();
 if(phase==0&&!held){
  held=1;
  if(y<40&&x>=110&&x<220)focus=0;
  if(y>=40)focus=y>=210&&x>=240?2:1;
  touch(x,y);
 }else if(phase==1&&held)move_touch(x,y);
 else return 0;
 commit(old);
 return 1;
}
/* Layer 18 uses 480 x 272 coordinates. Native fill takes packed RGBA. */
extern void fill_native(int,const unsigned short *,unsigned);
#ifdef EQ_FINAL_FRAME
static volatile unsigned short *panel_frame;
#endif
void rect(int x,int y,int w,int h,int rgb,int radius){
 (void)radius;
 if(x<0){w+=x;x=0;}
 if(y<0){h+=y;y=0;}
 if(x+w>480)w=480-x;
 if(y+h>272)h=272-y;
 if(w<=0||h<=0)return;
#ifdef EQ_FINAL_FRAME
 if(panel_frame){
  unsigned short pixel=((rgb>>8)&0xf800)|((rgb>>5)&0x07e0)|((rgb>>3)&31);
  for(int row=0;row<h;row++){
   volatile unsigned short *p=panel_frame+(y+row)*480+x;
   for(int col=0;col<w;col++)p[col]=pixel;
  }
  return;
 }
#endif
 unsigned short box[]={x,y,w,h};
 fill_native(18,box,((unsigned)rgb<<8)|255);
}
void line(int x,int y,int a,int b,int rgb,int width){
 int dx=a-x,dy=b-y;
 if(dx<0)dx=-dx;
 if(dy<0)dy=-dy;
 if(!dx||!dy){
  rect((x<a?x:a)-width/2,(y<b?y:b)-width/2,dx+width,dy+width,rgb,0);
  return;
 }
 int sx=x<a?1:-1,sy=y<b?1:-1,err=dx-dy;
 for(;;){
  rect(x-width/2,y-width/2,width,width,rgb,0);
  if(x==a&&y==b)break;
  int e=2*err;
  if(e> -dy){err-=dy;x+=sx;}
  if(e<dx){err+=dx;y+=sy;}
 }
}
void dot(int x,int y,int r,int rgb){
 for(int j=-r;j<=r;j++){
  int i=r;
  while(i*i+j*j>r*r)i--;
  rect(x-i,y+j,2*i+1,1,rgb,0);
 }
}

// Called after tick scaling. The stock tail reads the dial event bytes,
// edits the selected row and sets the native redraw flag.
extern void decoded_turn(void);
int panel_dial(void){
 volatile unsigned char *dial=(volatile unsigned char *)0x203801a0;
 if(!panel_active()||held||!dial[1])return 0;
 volatile unsigned short *ctx=(volatile unsigned short *)0x203804c8;
 unsigned short row=ctx[6],field=ctx[8];
 unsigned before=revision;
 ctx[6]=606+((band_count()==10&&focus==1)?31+selected():1+3*selected()+focus);
 ctx[8]=0;
 decoded_turn();
 ctx[6]=row;ctx[8]=field;
 return before!=revision;
}
/* Caller owns two independent erase units. Program the final byte last.
 * No flash addresses are selected by this adapter. */
static unsigned slot_sequence(const unsigned char *p){
 return (unsigned)p[0]|(unsigned)p[1]<<8|(unsigned)p[2]<<16|(unsigned)p[3]<<24;
}
static int slot_ok(const unsigned char *p){
 return p && p[106]==0x54 && p[107]==0x51 &&
  crc(p,104)==(p[104]|p[105]<<8);
}
int make_slot(unsigned char *p,unsigned capacity,unsigned seq){
 if(!p||capacity<108)return 0;
 for(int i=0;i<4;i++)p[i]=seq>>(8*i);
 if(save_profiles(p+4,100)!=100)return 0;
 unsigned c=crc(p,104);
 p[104]=c;p[105]=c>>8;p[106]=0x54;p[107]=0x51;
 return 108;
}
int restore_slots(const unsigned char *a,const unsigned char *b){
 int x=slot_ok(a),y=slot_ok(b);
 if(!x&&!y)return 0;
 unsigned delta=x&&y?slot_sequence(b)-slot_sequence(a):0;
 if(y&&(!x||(delta&&delta<0x80000000u))){
  if(radio_restore(b+4,100))return 2;
  return x&&radio_restore(a+4,100);
 }
 if(x&&radio_restore(a+4,100))return 1;
 return y&&radio_restore(b+4,100)?2:0;
}

/* Screen-specific paths behind the stock touch, dial and render dispatchers. */
extern void read_touch(unsigned short *,unsigned short *,unsigned);
extern int stock_dial(int),stock_present(void);
static void request_panel_update(void){
 volatile unsigned char *flags=(volatile unsigned char *)0x203806f7;
 *flags|=0x40;
}
#ifdef EQ_EXIT_MAIN
static int swallow_close;
int panel_exit_main(void){
 if(!opened)return ((int (*)(void))0x20087278)();
 panel_close();
 ((void (*)(unsigned))0x200f1708)(0);
 request_panel_update();
 return 4;
}
#endif
void panel_read_touch(unsigned short *x,unsigned short *y,unsigned channel){
 read_touch(x,y,channel);
#ifdef EQ_EXIT_MAIN
 if(swallow_close){
  if(*x==9999 && *y==9999)swallow_close=0;
  *x=*y=9999;
  return;
 }
 if(opened && !held && *x<42 && *y<39){
  swallow_close=1;
  panel_exit_main();
  *x=*y=9999;
  return;
 }
#endif
 if(!panel_active()){
  if(opened)panel_close();
  return;
 }
#ifdef EQ_LIVE_PANEL
 // Consume the entire close gesture, so it never keys the view underneath.
 if(held==2){
  if(*x==9999 && *y==9999){
   panel_close();
   if(panel_screen()==362){
    void (*back)(void)=(void *)0x200f0a5c;
    back();
   }
   request_panel_update();
  }else if(*x>=42||*y>=39)held=3;
  *x=*y=9999;
  return;
 }
 if(held==3||(!held&&*x<42&&*y<39)){
  if(!held)held=2;
  else if(*x==9999&&*y==9999)held=0;
  *x=*y=9999;
  return;
 }
#endif
 if(*x==9999 && *y==9999){
  if(held)panel_input(2,0,0);
 }else if(panel_input(held?1:0,*x,*y))request_panel_update();
 *x=*y=9999;
}
int panel_dispatch_dial(int mode){
 if(!panel_active())return stock_dial(mode);
 return panel_dial();
}
static void eq_service(void);
int panel_present(void){
 eq_service();
#ifdef EQ_FINAL_FRAME
 int result=stock_present();
 if(panel_active()){
  const unsigned index=*(volatile unsigned char *)0x20380cc0;
  if(index<2){
   panel_frame=(volatile unsigned short *)(0x208ae000u+index*0x3fc00u);
   panel_draw();
   __asm__ volatile("dsb sy" ::: "memory");
   panel_frame=0;
  }
 }
 return result;
#else
 if(panel_active())panel_draw();
 return stock_present();
#endif
}

/* Storage layout must be supplied by a verified platform binding.
   No default addresses. Only the isolated device test binds this adapter. */
extern int settings_read(unsigned,void *,unsigned);
extern int settings_write(unsigned,const void *,unsigned);
// Reserved virtual addresses identify the two files only inside this adapter.
static int sd_slots;
static int sd_transfer(unsigned addr,void *buf,unsigned n,int writing){
 const char *path=addr<128?"C:\\IC-705\\TXEQA.BIN":"C:\\IC-705\\TXEQB.BIN";
 int (*open_file)(const char *,unsigned,unsigned *)=(void *)0x202401e0;
 int (*seek)(unsigned,unsigned,unsigned,unsigned *)=(void *)0x2024027c;
 int (*transfer)(unsigned,void *,unsigned,unsigned *)=writing?(void *)0x20240230:(void *)0x20240218;
 int (*close_file)(unsigned)=(void *)0x202401fc;
 unsigned handle,pos,done=0,off=addr%128;
 if(addr>=256||off+n>108)return 1;
 if(open_file(path,writing?1:0,&handle)){
  // Create only while loading a complete slot. O_CREAT|O_WRONLY has
  // neither truncate nor append. Check the resulting length before writing.
  if(writing||off||n!=108||open_file(path,0x201,&handle))return 1;
  int (*write_file)(unsigned,void *,unsigned,unsigned *)=(void *)0x20240230;
  int failed=seek(handle,0,2,&pos);
  if(!failed&&!pos){
   unsigned char blank[108];
   for(unsigned i=0;i<108;i++)blank[i]=255;
   failed=write_file(handle,blank,108,&done)||done!=108;
  }
  if(close_file(handle)||failed||open_file(path,0,&handle))return 1;
  done=0;
 }
 int err=seek(handle,off,0,&pos);
 if(!err&&pos==off)err=transfer(handle,buf,n,&done);
 int closed=close_file(handle);
 return err||closed||done!=n;
}
static int slot_read(unsigned a,void *p,unsigned n){
 return sd_slots?sd_transfer(a,p,n,0):settings_read(a,p,n);
}
static int slot_write(unsigned a,const void *p,unsigned n){
 return sd_slots?sd_transfer(a,(void *)p,n,1):settings_write(a,p,n);
}
static unsigned slot_base[2],slot_index,slot_seq,stored_revision;
static int storage_bound;
static unsigned active_slot;
unsigned eq_storage_active(void){return active_slot;}
static unsigned char records[2][108];
static int known_slot(const unsigned char *p){
 unsigned i=0;
 while(i<108&&p[i]==255)i++;
 if(i==108)return 1;
 return slot_ok(p)&&p[4]=='T'&&p[5]=='E'&&p[6]=='Q'&&(p[7]>=4&&p[7]<=6)&&p[8]==45&&
        crc(p+4,98)==(p[102]|p[103]<<8);
}
static int same_bytes(const unsigned char *a,const unsigned char *b,unsigned n){
 for(unsigned i=0;i<n;i++)if(a[i]!=b[i])return 0;
 return 1;
}
int eq_storage_start(unsigned a,unsigned b){
 storage_bound=0;active_slot=0;
 if((a|b)&127u||a==b||a>0x3ff80||b>0x3ff80)return 0;
 if(!radio_init())return 0;
 if(slot_read(a,records[0],108)||slot_read(b,records[1],108))return 0;
 unsigned active=active_slot=restore_slots(records[0],records[1]);
 // A surviving profile can be restored even if the other slot is unsafe.
 for(unsigned j=0;j<2;j++){
  if(known_slot(records[j]))continue;
  // Invalidation is the first verified write. Reuse only the interrupted
  // dedicated SD slot while the other file holds a restorable profile.
  if(!sd_slots||active!=2-j||records[j][107]!=0)return 0;
 }
 slot_base[0]=a;slot_base[1]=b;
 slot_index=active==1?1:0;
 slot_seq=active?slot_sequence(records[active-1]):0;
 stored_revision=revision;
 storage_bound=1;
 return 1;
}
int eq_storage_flush(void){
 if(!storage_bound)return 0;
 if(stored_revision==revision)return 1;
 unsigned char data[108],verify[108],invalid=0;
 unsigned base=slot_base[slot_index],snapshot=revision;
 if(make_slot(data,108,slot_seq+1)!=108||snapshot!=revision)return 0;
 // Detect competing writers before invalidating either copy.
 for(unsigned j=0;j<2;j++)
  if(slot_read(slot_base[j],verify,108)||!same_bytes(records[j],verify,108))return 0;
 unsigned char *prior=records[slot_index];
 if(slot_write(base+107,&invalid,1)||slot_read(base+107,verify,1)||verify[0])return 0;
 prior[107]=0;
 if(slot_write(base,data,107)||slot_read(base,verify,108)||verify[107])return 0;
 // A short transfer can be retried only if the untouched suffix still matches.
 unsigned n=0;
 while(n<107&&verify[n]==data[n])n++;
 if(!same_bytes(prior+n,verify+n,107-n))return 0;
 for(unsigned i=0;i<n;i++)prior[i]=verify[i];
 if(n!=107)return 0;
 if(slot_write(base+107,data+107,1)||slot_read(base,verify,108)||!same_bytes(data,verify,108))return 0;
 prior[107]=data[107];
 active_slot=slot_index+1;slot_seq++;slot_index^=1;stored_revision=snapshot;
 return 1;
}

// The original Thumb memcpy must finish before EQ scheduling begins.
// Defer settings I/O until the display loop, outside the restore copy.
static unsigned restored;
void *eq_restore_copy(void *dst,const void *src,unsigned n){
 void *(*copy)(void *,const void *,unsigned)=(void *)0x202c9269;
 void *result=copy(dst,src,n);
 restored=1;
 return result;
}
// Only a platform with independently allocated slots may provision these.
volatile unsigned eq_slot_layout[2]={~0u,~0u};
volatile unsigned eq_transport_enabled,eq_sd_enabled;
extern int queue_eq_part(unsigned,unsigned,unsigned);
static void eq_service(void){
 static unsigned started,sequence,index,submitted,idle,last;
 // Opening the editor also establishes a valid, initialized profile on
 // boots that did not run the settings-copy callback.
#ifdef EQ_LIVE_PANEL
 if(opened)restored=1;
#endif
 if(!restored)return;
 if(!started){
  if(!radio_init())return;
  if(eq_slot_layout[0]!=~0u&&eq_slot_layout[1]!=~0u)
   eq_storage_start(eq_slot_layout[0],eq_slot_layout[1]);
  else if(eq_sd_enabled){
   sd_slots=1;
   static unsigned cooldown;
   if(cooldown){cooldown--; }
   else if(!eq_storage_start(0,128)){cooldown=120;}
   if(!storage_bound){
    // Continue DSP service while the card mounts.
    goto transport;
   }
  }
  started=1;
 }
 if(storage_bound&&stored_revision!=revision){
  if(held||last!=revision){idle=0;last=revision;}
  else if(++idle>=30){idle=0;eq_storage_flush();}
 }
transport:
 if(!eq_transport_enabled||submitted==revision)return;
 if(sequence!=revision){sequence=revision;index=0;}
 // Queue a bounded burst only on an idle ring. An edit in flight restarts
 // at packet zero. Submission does not imply DSP acknowledgment.
 if(queue_eq_part(sequence,index,9)==9){
  index+=9;
  if(index==90){submitted=sequence;index=0;}
 }
}
