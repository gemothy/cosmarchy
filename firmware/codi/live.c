// Offline Cosmarchy protocol replay. No serial device or GPIO access.
#include <stdio.h>
#include <stdlib.h>
#include "codi.h"
static uint16_t pixels[536*240];
int main(int argc,char **argv){
 uint8_t clock[44],battery[18];
 Status s={.companion=COSMORCA};
 if(argc!=2)return 1;
 s.charging=atoi(argv[1])==1;
 if(fread(clock,1,44,stdin)!=44||fread(battery,1,18,stdin)!=18||
    !accept_frame(&s,clock,44)||!accept_frame(&s,battery,18))return 2;
 fprintf(stderr,"Cosmarchy %02d:%02d %d%% charging=%d\n",s.hour,s.minute,s.level,s.charging);
 for(int t=0;t<96;t++){
   render(pixels,&s,s.charging?CHARGE:IDLE,t);
   if(fwrite(pixels,1,sizeof pixels,stdout)!=sizeof pixels)return 3;
 }
 return 0;
}
