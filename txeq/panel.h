/* Host graphics interface. Colors are 0xRRGGBB. Text is centered. */
extern void HOST(rect) rect(int,int,int,int,int,int);
extern void HOST(line) line(int,int,int,int,int,int);
extern void HOST(dot) dot(int,int,int,int);
extern void HOST(label) label(int,int,const char*,int,int);
enum {white=0xf3f7ff, muted=0x9cb3cc, orange=0xffae44, cyan=0x61e3ff,
      dark=0x07101d, key=0x20354e, grid=0x24354b};
static char freq_text[10][9];
static void frequency_labels(void){
 for(int i=0;i<count;i++){
  int v=hz[i],n=0;char rev[4];
  do{rev[n++]='0'+v%10;v/=10;}while(v);
  int j=0;while(n)freq_text[i][j++]=rev[--n];
  freq_text[i][j++]=' ';freq_text[i][j++]='H';freq_text[i][j++]='z';freq_text[i][j]=0;
 }
}
static const char *levels[]={"-18","-17.5","-17","-16.5","-16","-15.5","-15","-14.5","-14","-13.5","-13","-12.5","-12","-11.5","-11","-10.5","-10","-9.5","-9","-8.5","-8","-7.5","-7","-6.5","-6","-5.5","-5","-4.5","-4","-3.5","-3","-2.5","-2","-1.5","-1","-0.5","0","+0.5","+1","+1.5","+2","+2.5","+3","+3.5","+4","+4.5","+5","+5.5","+6","+6.5","+7","+7.5","+8","+8.5","+9","+9.5","+10","+10.5","+11","+11.5","+12","+12.5","+13","+13.5","+14","+14.5","+15","+15.5","+16","+16.5","+17","+17.5","+18"};
static int yval(double v){return clamp((int)(98.5-v*50/scale),45,151);}
void render(void){
 frequency_labels();
 int pick=on?orange:muted,ink=on?cyan:muted;
 rect(0,0,480,272,dark,0);
 rect(0,0,480,39,0x112238,0);
 for(int i=0;i<5;i++){
  int h=(int[]){5,9,13,6,10}[i];
  line(12+5*i,19-h,12+5*i,19+h,orange,3);
 }
 label(77,20,"TX EQ",21,white);
 label(165,20,freq_text[sel],17,pick);
 rect(220,3,52,33,key,4);
 label(246,13,count==5?"5":"10",15,cyan);
 label(246,28,"BANDS",10,white);
 rect(276,3,87,33,key,4);label(319,20,"RESET",15,white);
 rect(368,3,108,33,on?0x104644:0x483426,4);
 dot(382,20,4,on?0x66f4bb:orange);label(431,20,on?"EQ ON":"BYPASS",15,on?0x66f4bb:orange);
 graph_scale();
 int prev=0,last=0;
 for(int x=32;x<=466;x++){
  double f=xfreq(x);int yy=yval(response(f,-1));
  if(yy!=98)line(x,98,x,yy,on?0x11384c:0x1a2637,1);
 }
 for(int i=-2;i<=2;i++)line(32,98+i*25,466,98+i*25,i?grid:0x637b93,1);
 label(15,50,scale==6?"+6":scale==12?"+12":scale==18?"+18":"+30",12,muted);
 label(15,98,"0",12,muted);
 label(15,146,scale==6?"-6":scale==12?"-12":scale==18?"-18":"-30",12,muted);
 for(int i=0;i<count;i++)line(xband(i),46,xband(i),150,sel==i?0x936737:0x364b60,1);
 for(int x=32;x<=466;x++){
  double f=xfreq(x);
  int yy=yval(response(f,-1)),sy=yval(response(f,sel));
  if(x>32){
   if(g[sel]&&x%7<4)line(x-1,last,x,sy,pick,1);
   line(x-1,prev,x,yy,ink,2);
  }
  prev=yy;last=sy;
 }
 for(int i=0;i<count;i++){
  int x=xband(i),y=yval(response(hz[i],-1)),chosen=i==sel;
  dot(x,y,chosen?9:7,dark);dot(x,y,chosen?7:5,chosen?pick:ink);
  if(!chosen)dot(x,y,3,dark);
  int w=count==5?96:48,mid=w*i+w/2;
  rect(2+w*i,157,w-4,50,chosen?pick:0x172c43,4);
  label(mid,171,freq_text[i],count==5?16:10,chosen?dark:white);
  label(mid,193,levels[g[i]+36],count==5?15:13,chosen?dark:ink);
 }
 for(int i=0;i<4;i++){
  int x=(int[]){2,181,242,421}[i];
  rect(x,212,56,57,key,5);
  line(x+19,240,x+37,240,white,3);
  if(i%2)line(x+28,231,x+28,249,white,3);
 }
 label(119,224,"GAIN  dB",13,muted);
 label(119,250,levels[g[sel]+36],25,pick);
 label(360,224,"Q",14,muted);
 char vq[]="10.0";
 int a=q[sel];vq[1]='0'+(a/10)%10;vq[3]='0'+a%10;
 label(360,250,vq+(a<100),24,pick);
}
