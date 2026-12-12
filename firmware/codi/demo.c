#include "codi.h"
#include <stdio.h>
#include <assert.h>
static uint16_t pixels[536*240];
#include <string.h>
int main(int argc,char **argv){
 Status s={.companion=COSMORCA};
 if(argc==2 && !strcmp(argv[1],"cat"))s.companion=CAT;
 else if(argc!=1 && (argc!=2 || strcmp(argv[1],"cosmorca")))return 2;
 uint8_t time[44]={'X','!','X','!',0,0,0,44,0,0,0,8,0,0,4,210,[31]=20,[35]=48};
 uint8_t bat[18]={'X','!','X','!',0,0,0,18,0,0,0,42,0,0,4,210,0,82};
 assert(accept_frame(&s,time,44)&&s.hour==20&&s.minute==48);
 assert(!accept_frame(&s,time,43));time[35]=60;
 assert(!accept_frame(&s,time,44)&&s.minute==48);
 assert(accept_frame(&s,bat,18)&&s.level==82&&!s.charging);
 bat[17]=255;assert(!accept_frame(&s,bat,18));
 for(int t=0;t<288;t++){
 int scene=t/72;
 bat[17]=82+(scene==CHARGE?128:0);
 assert(accept_frame(&s,bat,18)&&s.charging==(scene==CHARGE));
 render(pixels,&s,s.charging?CHARGE:scene,t);
 if(fwrite(pixels,1,sizeof pixels,stdout)!=sizeof pixels)return 1;
 }
}
