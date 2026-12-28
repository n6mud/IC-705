/* Freestanding ARM panel math. Inputs are positive ratios, audio angles
 * through pi/3 and powers of 10 or 200 at 48 kHz. */
double eqsin(double x){
 double t=x,y=x;
 for(int i=2;i<=18;i+=2){t*=-x*x/(i*(i+1));y+=t;}
 return y;
}
double eqcos(double x){
 double t=1,y=1;
 for(int i=2;i<=18;i+=2){t*=-x*x/(i*(i-1));y+=t;}
 return y;
}
static const double ln2=.69314718055994530942;
double eqlog(double x){
 if(!(x>0))return -700.;
 int k=0;
 while(x>=2 && k<1024){x*=.5;k++;}
 while(x<1){x*=2;k--;}
 double t=(x-1)/(x+1),s=t,t2=t*t;
 for(int i=3;i<=35;i+=2){t*=t2;s+=t/i;}
 return k*ln2+2*s;
}
double eqpow(double a,double b){
 double x=b*eqlog(a),scale=1;
 while(x>.5){x-=ln2;scale*=2;}
 while(x<-.5){x+=ln2;scale*=.5;}
 double y=1;
 for(int i=16;i>0;i--)y=1+y*x/i;
 return scale*y;
}

/* Original five-column glyphs. Each column runs top to bottom. */
extern void rect(int,int,int,int,int,int);
static const unsigned char glyph[128][5]={
 ['0']={62,81,73,69,62},['1']={0,66,127,64,0},['2']={98,81,73,73,70},
 ['3']={34,65,73,73,54},['4']={24,20,18,127,16},['5']={39,69,69,69,57},
 ['6']={62,73,73,73,50},['7']={1,113,9,5,3},['8']={54,73,73,73,54},
 ['9']={38,73,73,73,62},['.']={0,96,96,0,0},['-']={8,8,8,8,8},['+']={8,8,62,8,8},
 ['A']={126,9,9,9,126},['B']={127,73,73,73,54},['D']={127,65,65,34,28},
 ['E']={127,73,73,73,65},['G']={62,65,73,73,58},['H']={127,8,8,8,127},
 ['I']={65,65,127,65,65},['N']={127,4,8,16,127},['O']={62,65,65,65,62},
 ['P']={127,9,9,9,6},['Q']={62,65,81,33,94},['R']={127,9,25,41,70},
 ['S']={38,73,73,73,50},['T']={1,1,127,1,1},['X']={99,20,8,20,99},
 ['Y']={3,4,120,4,3},['d']={56,68,68,72,127},['z']={68,100,84,76,68}
};
void label(int x,int y,const char *text,int size,int color){
 int n=0,w=(size+3)/8,h=(size+2)/8;
 while(text[n])n++;
 if(size==21)w=2;
 if(n>=6 && size<=13)w=1;
 x-=(n*6-1)*w/2;y-=7*h/2;
 for(;*text;text++,x+=6*w){
  const unsigned char *g=glyph[*text&127];
  for(int c=0;c<5;c++){
   for(int j=0;j<7;){
    if(!(g[c]&(1<<j))){j++;continue;}
    int first=j++;
    while(j<7 && (g[c]&(1<<j)))j++;
    rect(x+c*w,y+first*h,w,(j-first)*h,color,0);
   }
  }
 }
}

