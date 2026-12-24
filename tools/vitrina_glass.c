// Стекло витрины: сцена + иней (кристаллы настоящей съёмки) + дыхание + след пальца. Собирает tools/vitrina2.py (cc -O3).
#include <stdint.h>
static inline float cl(float v,float a,float b){return v<a?a:v>b?b:v;}
void glass(uint8_t*o,const uint8_t*S,const uint8_t*B,const uint8_t*M,const uint8_t*iL,const uint8_t*iA,
 const float*L,const float*G,const uint8_t*Wm,const uint8_t*R,int n,float k,float w,const float*amb,float inner,
 float iceop,float fogmul,const float*fogadd,float linegain,float ridge){
 for(int i=0;i<n;i++){
  float a=iA[i]*(1/255.f), l=iL[i]*(1/255.f);
  float c=cl((L[i]+k*(a-.5f))/w,0,1); c=c*c*(3-2*c);
  float wl=Wm[i]*(1/255.f), deep=cl(L[i]*1.6f,0,1), op=c*(.10f+.38f*deep+(.86f-.36f*deep)*a)*iceop*(1-wl), wet=4*c*(1-c);
  float g=cl(G[i],0,1)*(1-.80f*c), gw=g*(1-wl), mb=c*(.55f+.8f*deep); if(mb>1)mb=1; mb*=1-.8f*wl;
  float rg=R[i]*(1/255.f)*g*ridge, li=1+linegain*wl*g;
  for(int q=0;q<3;q++){
   int j=i*3+q; float s=S[j],b=B[j];
   float x=s+(b-s)*mb;
   x=x*(1-op)+(.30f+1.15f*l*l)*(amb[q]+inner*b)*op;
   x+=wet*(7+.12f*b);
   x=x*li;
   float f=M[j]*fogmul+fogadd[q];
   x+=(f-x)*gw;
   x+=rg*(24+.5f*b);
   o[j]=(uint8_t)cl(x+.5f,0,255);
  }}
}
// смешать две картинки по маске 0..255
void mix(uint8_t*o,const uint8_t*A,const uint8_t*B,const uint8_t*m,int n){
 for(int i=0;i<n;i++){int k=m[i];k+=k>>7;for(int q=0;q<3;q++){int j=i*3+q;o[j]=(A[j]*(256-k)+B[j]*k)>>8;}}
}
