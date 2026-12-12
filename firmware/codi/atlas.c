// Host-only generator. Reuse the exact panel art on the Home screen.
#include <stdio.h>
#include <string.h>
#include "codi.c"

// Home has a separate waterline so the orca can disappear all the way
// beneath it. Draw the same head as CODI, then occlude it with the swells.
static void water(int t){
 for(int x=0;x<192;x+=4){
  int i=x/4;
  int crest=170+wave(i+t,6)+wave(48-i+t/2,4);
  int foam=183+wave(48-i+t,5);
  box(x,crest,4,192-crest,purple);
  box(x,crest,4,4,i%12<4?cyan:lilac);
  box(x,foam,4,192-foam,night);
  box(x,foam,4,3,violet);
 }
}

static void bubbles(int t){
 for(int k=0;k<6;k++){
  int a=(t+5*k)%30;
  int x=24+k*28+wave(a+k,6),y=169-4*a;
  int r=3+(k%3)*2;
  if(a>25){star(x,y,30-a,cyan);continue;}
  roundbox(x-r,y-r,2*r,2*r,4,k%2?blue:violet);
  if(r>3)box(x-r+2,y-r+2,2*r-4,2*r-4,0);
  box(x-r,y-r,4,4,cyan);
 }
}

// The flukes fold down from their tips as the tail slips under.
static void flukes(int f){
 int h=78-(f-8)*(f-8)*2;
 int x=80+2*f,y=172-h;
 for(int i=0;i<2;i++){
  int side=i?1:-1;
  for(int k=0;k<16;k++){
   int u=x+side*k*4;
   int v=y+14-(k*(22-f))/10-k*k/15+side*wave(f,4)*k/6;
   int depth=k<6?22+3*k:40-2*(k-6);
   if(k>=11)depth=(16-k)*6;
   box(u,v,4,depth,night);
   box(u,v,4,4,cyan);
   box(u,v+depth-4,4,4,violet);
   if(k>=4 && k<13)box(u,v+4,4,4,blue);
  }
 }
 for(int k=0;k<15;k++){
  int w=k<5?20-2*k:10+k/2;
  int u=x+wave(f+k,4);
  box(u-w,y+32+4*k,2*w,4,night);
  box(u-w,y+32+4*k,4,4,blue);
  box(u+w-4,y+32+4*k,4,4,violet);
  if(k>3)box(u+w-8,y+32+4*k,4,4,lilac);
 }
}

static void splash(int f){
 for(int k=0;k<10;k++){
  int a=f-k%4;
  if(a<0 || a>16)continue;
  int x=96+(k%2?1:-1)*(33+a*(k/2+2)/2);
  int y=170-a*(16-a)*(k%3+2)/3;
  star(x,y,3+k%4,k%3?cyan:gold);
 }
}

static void home_orca(int n){
 // Four normal rows, then dive (48), fountain (24), pet (12).
 if(n<48){
  int i=n%12,scene=n/12;
  int sway=wave(i,3);
  orca(96+sway,98+2*sway,40+i*4,scene);
  water(i*2);
  return;
 }
 if(n<96){
  int f=n-48;
  int depth=f<12?f*f*2:f<27?196:f<39?(39-f)*(39-f)*4/3:wave(f-39,2)*2;
  if(f>=8 && f<34)bubbles(f-8);
  if(depth<174)orca(96,96+depth,40+f*2,f<12?SLEEP:MESSAGE);
  if(f>=11 && f<=27)flukes(f-11);
  water(f);
  if(f<20)splash(f);
  if(f>=29)splash(f-29);
  return;
 }
 if(n<120){
  int f=n-96;
  orca(94,116+wave(f*2,6),40+f*2,MESSAGE);
  water(f);
  // A fan of starlight from the blowhole, with staggered arcs.
  for(int k=-3;k<=3;k++){
   int a=f-(k+3)%4;
   if(a<0 || a>19)continue;
   int x=73+k*a;
   int y=65-a*(16-a)*3/4;
   star(x,y,4+(k+3)%3,k==0?gold:k%2?cyan:lilac);
  }
  return;
 }
 int f=n-120;
 orca(96,95+wave(f*2,5),40+f*2,MESSAGE);
 water(f);
 for(int k=0;k<3;k++){
  int a=f-k*2;
  if(a<0 || a>9)continue;
  int x=20+23*k+wave(a,3),y=82-a*8;
  int c=k==1?coral:lilac;
  box(x-8,y,6,4,c);box(x+2,y,6,4,c);
  box(x-10,y+4,20,6,c);box(x-6,y+10,12,4,c);box(x-2,y+14,4,4,c);
 }
}

int main(int argc,char **argv){
 if(argc!=2 || (strcmp(argv[1],"cat") && strcmp(argv[1],"cosmorca")))return 2;
 int which=!strcmp(argv[1],"cat")?CAT:COSMORCA;
 static uint16_t pixels[536*240];
 buf=pixels;
 int frames=which==COSMORCA?132:48;
 for(int n=0;n<frames;n++){
  memset(pixels,0,sizeof pixels);
  int t=40+(n%12)*4;
  if(which==COSMORCA)home_orca(n);
  else companion(which,103+wave(t/2,6),t,n/12);
  for(int y=0;y<192;y++)for(int x=0;x<192;x++){
   unsigned p=pixels[y*536+x];
   uint8_t rgba[]={255*(p>>11)/31,255*((p>>5)&63)/63,255*(p&31)/31,p?255:0};
   if(fwrite(rgba,1,4,stdout)!=4)return 1;
  }
 }
}
