#include "codi.h"
static unsigned be(const uint8_t *b){
 return (unsigned)b[0]<<24 | b[1]<<16 | b[2]<<8 | b[3];
}
// Input is one complete host frame, already delimited by the transport.
int accept_frame(Status *s,const uint8_t *b,unsigned n){
 if(n<16 || be(b)!=0x58215821 || be(b+4)!=n || (be(b+12)!=1234 && be(b+12)!=1))return 0;
 if(be(b+8)==42 && n==18 && !b[16] && (b[17]&127)<=100){
   s->level=b[17]&127;
   if(be(b+12)==1234)s->charging=b[17]>>7;
   return 1;
 }
 if(be(b+8)==8 && n==44 && be(b+28)<24 && be(b+32)<60){
   s->hour=be(b+28);s->minute=be(b+32);return 1;
 }
 return 0;
}
#define RGB(x) (((x>>8)&0xf800)|((x>>5)&0x7e0)|((x>>3)&31))
enum {ink=RGB(0x070722),night=RGB(0x110e32),purple=RGB(0x49268e),violet=RGB(0x8854ff),lilac=RGB(0xc9baff),white=RGB(0xfff6ef),cyan=RGB(0x45fdea),blue=RGB(0x3070dd),coral=RGB(0xff638d),gold=RGB(0xffc65d),mint=RGB(0x77ff95)};
static uint16_t *buf;
static void box(int x,int y,int w,int h,int c){
 if(x<0){w+=x;x=0;} if(y<0){h+=y;y=0;}
 if(x+w>536)w=536-x;
 if(y+h>240)h=240-y;
 if(w<=0||h<=0)return;
#ifdef CODI_PORTRAIT
 for(int i=x;i<x+w;i++)for(int j=y;j<y+h;j++)buf[i*240+(239-j)]=c;
#else
 for(int j=y;j<y+h;j++)for(int i=x;i<x+w;i++)buf[j*536+i]=c;
#endif
}
static void roundbox(int x,int y,int w,int h,int r,int c){
 box(x+r,y,w-2*r,h,c);box(x,y+r,w,h-2*r,c);
 box(x+r/2,y+r/2,w-r,h-r,c);
}
static const uint8_t font[][7]={
 {14,17,17,17,17,17,14},{4,12,4,4,4,4,14},{14,17,1,2,4,8,31},{30,1,1,14,1,1,30},{2,6,10,18,31,2,2},{31,16,16,30,1,1,30},{14,16,16,30,17,17,14},{31,1,2,4,8,8,8},{14,17,17,14,17,17,14},{14,17,17,15,1,1,14},
 {14,17,17,31,17,17,17},{30,17,17,30,17,17,30},{15,16,16,16,16,16,15},{30,17,17,17,17,17,30},{31,16,16,30,16,16,31},{31,16,16,30,16,16,16},{15,16,16,23,17,17,15},{17,17,17,31,17,17,17},{14,4,4,4,4,4,14},{7,2,2,2,2,18,12},{17,18,20,24,20,18,17},{16,16,16,16,16,16,31},{17,27,21,21,17,17,17},{17,25,25,21,19,19,17},{14,17,17,17,17,17,14},{30,17,17,30,16,16,16},{14,17,17,17,21,18,13},{30,17,17,30,20,18,17},{15,16,16,14,1,1,30},{31,4,4,4,4,4,4},{17,17,17,17,17,17,14},{17,17,17,17,17,10,4},{17,17,17,21,21,21,10},{17,17,10,4,10,17,17},{17,17,10,4,4,4,4},{31,1,2,4,8,16,31},
 {0,0,4,0,4,0,0},{24,25,2,4,8,19,3}};
static void label(int x,int y,const char *s,int p,int c){
 while(*s){
 char a=*s++;int k=a==':'?36:a=='%'?37:a>='A'?a-'A'+10:a-'0';
 if(a=='+'){box(x,y+3*p,5*p,p,c);box(x+2*p,y+p,p,5*p,c);}
 if(k>=0&&k<38)for(int j=0;j<7;j++)for(int i=0;i<5;i++)
 if(font[k][j]&(16>>i))box(x+i*p,y+j*p,p,p,c);
 x+=6*p;
 }}
static int wave(int t,int h){int a=t%(4*h);return a<2*h?a-h:3*h-a;}
static void star(int x,int y,int r,int c){
 box(x-r,y,r*2+2,2,c);box(x,y-r,2,2*r+2,c);if(r>4)box(x-1,y-1,4,4,c);
}
enum { WINK = SLEEP+1 };
// Cosmorca rises in profile. All contours are in four-pixel cells.
static void orca(int x,int y,int t,int mode){
 // Nape to upper lip, then the curved boundary of the white throat.
 static const uint8_t head[][2]={
  {26,30},{24,31},{22,32},{20,32},{17,32},{15,31},{14,31},{12,30},
  {11,30},{10,29},{9,29},{8,28},{8,28},{7,27},{6,27},{6,26},
  {5,26},{5,25},{4,25},{4,24},{4,24},{3,23},{3,23},{3,23},
  {2,23},{2,23},{2,24},{2,24},{1,25},{1,26},{1,27},{1,28},
  {1,29},{0,30},{0,31},{0,32},{0,33},{0,34},{0,35},{0,36}};
 static const uint8_t patch[][2]={
  {12,14},{10,14},{9,14},{8,15},{7,15},{7,15},{6,15},{6,14},
  {5,14},{5,13},{5,13},{5,12},{5,11},{5,10},{6,9}};
 int sea=y+81;
 int phase=t%192;
 int dive=phase<36?36-phase:phase>174?(phase-174)*2:0;
 int top=y-73+wave(t/2,6)+dive*dive/11+(mode==SLEEP?9:0);
 // Keep spray behind the face.
 for(int k=0;k<6;k++){
  int age=(t+8*k)%48;
  int u=x+(k%2?1:-1)*(68+age/2);
  star(u,sea-age*(48-age)/13,age<30?4:2,k%3?cyan:gold);
 }
 int left=x-90;
 // Pivot the pale jaw at the corner of the mouth. Open wider during play.
 int gap=mode==SLEEP?0:(mode==PLAY||mode==WINK)?12:8+wave(t/3,2);
 for(int j=0;j<(int)(sizeof head/sizeof *head) && top+4*j<sea+18;j++){
  int l=head[j][0],r=head[j][1],row=top+4*j;
  if(j>=9){
   int hinge=j<25?25-j:0;
   int lip=r+(gap*hinge+8)/16;
   int tip=29+gap;
   int chin=j<12?tip+j-9:j<25?tip+3+((40-tip-3)*(j-12))/13:40+(j-25)/6;
   box(left+4*lip,row,4*(chin-lip+1),4,white);
   box(left+4*chin,row,4,4,lilac);
   if(j>=12 && j<25 && gap){
    box(left+4*lip,row,4,4,j>19?purple:j>14?coral:lilac);
    if(j>=17)box(left+4*(lip+1),row,4,4,lilac);
   }
  }
  for(int i=l;i<r;i++){
   int c=night;
   if(i<=l+2 && j<16)c=blue;
   if(j>=19 && j<34 && i>=patch[j-19][0] && i<patch[j-19][1])
    c=i==patch[j-19][0]?lilac:white;
   if(!j || i==l || i<head[j-1][0])c=j<21?cyan:violet;
   else if(i==r-1)c=j<5?cyan:j<25?violet:purple;
   box(left+4*i,row,4,4,c);
  }
 }
 // Near flipper breaks the water along the white throat.
 for(int k=0;k<12;k++){
  int row=top+128+4*k;
  if(row>=sea+14)break;
  int edge=left+4*(33+k);
  box(left+120,row,edge-left-116,4,night);
  box(edge,row,4,4,k<4?blue:violet);
 }
 // Glint on the melon and a single eye just forward of the patch.
 box(left+76,top+24,12,4,lilac);
 box(left+68,top+28,8,4,white);
 box(left+64,top+32,4,8,lilac);
 int u=left+74,v=top+77;
 int iris=mode==CHARGE?gold:cyan;
 if(mode==WINK){
  box(u-6,v-5,12,5,cyan);
  box(u-11,v,6,5,cyan);box(u+5,v,6,5,cyan);
 }else if(mode==SLEEP || t%113<3){
  box(u-8,v+2,8,4,lilac);box(u,v-2,8,4,lilac);
 }else{
  box(u-10,v-4,20,8,iris);
  box(u-6,v-8,12,16,iris);
  box(u-2,v-6,7,10,ink);
  box(u-4,v-6,4,4,white);
 }
 // Two luminous swells and reflected stars.
 for(int i=0;i<52;i++){
  int u=x-94+4*i;
  int edge=i<26?i:51-i;
  int crest=sea+wave(t/3+i,6)+wave(t/4+46-i,4);
  if(edge<6)crest-=10-2*edge;
  if(i>=45)crest=sea-3+5*(i-45);
  if(crest>=sea+25)continue;
  box(u,crest,4,sea+46-crest,purple);
  box(u,crest,4,4,edge<6?cyan:lilac);
  int foam=sea+12+wave(t/2+46-i,6);
  if(foam<crest)foam=crest+4;
  box(u,foam,4,sea+46-foam,night);
  box(u,foam,4,3,violet);
 }
 if(mode!=SLEEP)for(int k=-1;k<=1;k++){
  int age=(t+16*(k+1))%48;
  star(x-30+k*(age/2+6),top+14-age*3/4,age<36?3+age/10:2,k?cyan:gold);
 }
}
static void cat(int x,int y,int t,int mode){
 // segmented tail, boots, flight suit
 for(int i=0;i<12;i++)roundbox(x+32+i*4,y+58-i*i/3+wave(t+i,4),16,16,4,i>8?white:violet);
 for(int i=-1;i<=1;i+=2){
 roundbox(x+i*21-13,y+63+i*wave(t,4),26,20,6,lilac);
 roundbox(x+i*21-13,y+72+i*wave(t,4),26,12,4,violet);
 int a=(mode==PLAY||mode==WINK)&&i==1?wave(t*2,10)-23:0;
 roundbox(x+i*38-11,y+34+a,22,26,6,lilac);
 roundbox(x+i*38-9,y+42+a,18,14,4,white);
 }
 roundbox(x-34,y+22,68,52,12,lilac);roundbox(x-28,y+22,56,44,8,white);
 box(x-27,y+35,54,8,coral);box(x-15,y+48,30,14,purple);
 box(x-10,y+52,6,6,mode==CHARGE?mint:cyan);box(x,y+52,10,6,violet);
 for(int i=-1;i<=1;i+=2){
 for(int j=0;j<8;j++){
 box(x+i*41-5-3*j,y-64+5*j,10+6*j,6,white);
 if(j>1)box(x+i*41-2*j+1,y-62+5*j,4*j-2,5,coral);
 }
 roundbox(x+i*61-10,y-16,20,36,6,violet);
 box(x+i*66-3,y-8,6,16,cyan);
 }
 roundbox(x-62,y-42,124,82,22,lilac);
 roundbox(x-62,y-46,124,80,22,white);
 roundbox(x-54,y-36,108,66,18,blue);
 roundbox(x-51,y-32,102,60,16,ink);
 box(x-34,y-27,24,4,purple);box(x-39,y-23,6,4,purple);
 for(int i=-1;i<=1;i+=2){
 int u=x+i*22+wave(t/3,3);
 if(mode==SLEEP||(mode!=WINK&&t%63<3))box(u-8,y,16,4,cyan);
 else if(mode==PLAY||(mode==WINK&&i==1)){box(u-8,y-9,16,5,cyan);box(u-10,y-5,5,7,cyan);box(u+6,y-5,5,7,cyan);}
 else roundbox(u-5,y-12,10,19,3,mode==CHARGE?gold:cyan);
 box(x+i*33-6,y+8,12,5,coral);
 box(x+i*5-4,y+12,8,4,cyan);box(x+i*10-2,y+8,4,5,cyan);
 }box(x-2,y+8,4,5,cyan);
}
static void companion(int which,int y,int t,int scene){
 if(which==COSMORCA)orca(94,y-wave(t/2,7),t,scene);
 else cat(95,y,t,scene);
}
void render(uint16_t *pixels,const Status *s,int scene,unsigned tick){
 render_reaction(pixels,s,scene==PLAY?IDLE:scene,tick,scene==PLAY?(tick%72)*1000/24:1000);
}
void render_reaction(uint16_t *pixels,const Status *s,int scene,unsigned tick,unsigned elapsed_ms){
 buf=pixels;int t=tick%60000;
 int accent=scene==CHARGE?gold:scene==SLEEP?lilac:cyan;
 box(0,0,536,240,ink);
 for(int i=0;i<65;i++){
 int x=(i*137+1608-t%1608/3)%536,y=(i*i*23+i*7+11)%236;
 if(x>190 && y>23 && y<211)continue;
 if(i%9==0)star(x,y,3+wave(t/2+i,3),i%2?lilac:violet);
 else box(x,y,3,3,i%3?purple:violet);}
 for(int i=0;i<15;i++){
 int sx=536-8*(t%130)+i*5,sy=8+2*(t%130)-i;
 if(sx<190||sy<25)box(sx,sy,6,3,i<3?white:i<8?cyan:purple);
 }
 // layered lunar ridges
 for(int x=0;x<536;x+=5){
 int h=20+wave((x+t)/3,14)+wave(x/8,8);
 box(x,240-h,5,h,purple);box(x,240-h,5,3,violet);
 box(x,225+wave((x+2*t)/5,10),5,30,night);}
 int y=113+wave(t/2,7);
 // Keep the sky and charging display on their own clock during a tap.
 if(elapsed_ms<1000 && scene!=SLEEP){
  int f=elapsed_ms*24/1000;
  int lift=f<4?2*f:f<12?12-f:0;
  companion(s->companion,y-lift,t,f<10?WINK:scene);
  static const uint8_t heart[]={54,127,127,62,28,8};
  int size=f<2?2: f<16?4: (24-f+1)/2;
  int x=163+wave(f,4), top=35-f;
  for(int row=0;row<6;row++)for(int col=0;col<7;col++)
   if(heart[row]&(1<<col))box(x+(col-3)*size,top+row*size,size,size,row==1&&col==1?white:coral);
 }else companion(s->companion,y,t,scene);
 if(scene==SLEEP){label(146,32-wave(t/2,6),"Z",3,lilac);label(172,12-wave(t/2,6),"Z",2,white);}
 if(scene==CHARGE)for(int i=0;i<5;i++){
 int k=(t+i*9)%44;box(41+i*36,220-k,4,3+k/5,gold);}
 int h=s->hour,m=s->minute,l=s->level;
 char clock[]={'0'+h/10,'0'+h%10,':','0'+m/10,'0'+m%10,0};
 char batt[]={'0'+l/100,'0'+l/10%10,'0'+l%10,'%',0};
 label(200,34,"COSMARCHY",3,accent);
 label(442,34,batt+(l<100)+(l<10),3,white);
 box(376,36,52,17,lilac);box(428,41,4,7,lilac);box(379,39,46,11,ink);
 box(381,41,42*l/100,7,accent);
 label(199,83,clock,11,purple);label(199,78,clock,11,white);
 if(t%24>=12)for(int i=0;i<2;i++)box(353,100+i*22,11,11,violet);
 label(200,181,scene==CHARGE?"CHARGING":scene==SLEEP?"GOOD NIGHT":"IN ORBIT",3,accent);
 for(int i=0;i<9;i++){int a=scene==SLEEP?3:12+wave(t*2+i*4,9);box(440+9*i,202-a,6,a,i<6?accent:violet);}
}

// 1 incoming, 2 connected, 3 outgoing.
void render_call(uint16_t *pixels,const Status *s,unsigned phase,unsigned seconds,unsigned tick,unsigned hold,const char *caller){
 int t=tick%60000;
 render(pixels,s,IDLE,t);
 box(190,0,346,240,ink);
 label(207,21,phase==1?"INCOMING":"COSMARCHY",3,lilac);
 for(int i=0;i<5;i++) {
   int h=10+wave(t/2+4*i,8);
   box(462+i*10,35-h,6,h,cyan);
 }
 if(phase==1){
   const char *id=!*caller?"UNKNOWN":*caller=='P'?"PRIVATE":caller;
   int n=0;
   while(id[n]) n++;
   label(207,63,id,n>13?3:n>10?4:5,white);
   roundbox(202,119,319,48,12,mint);
   label(214,134,"TAP TWICE",3,ink);
   label(401,134,"ANSWER",3,ink);
 }else if(phase==2){
   unsigned m=(seconds/60)%100,n=seconds%60;
   char elapsed[]={'0'+m/10,'0'+m%10,':','0'+n/10,'0'+n%10,0};
   label(207,57,"CONNECTED",3,mint);
   label(206,95,elapsed,9,white);
 }else{
   label(207,85,"DIALING",7,white);
 }
 roundbox(202,177,319,48,12,coral);
 label(phase==1?214:210,191,phase==1?"HOLD":"TAP THEN HOLD",3,ink);
 label(phase==1?382:461,191,phase==1?"DECLINE":"END",3,ink);
 box(208,229,306*(hold>1200?1200:hold)/1200,5,white);
}
