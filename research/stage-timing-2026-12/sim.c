#include <math.h>
/* 配列は銘柄ごとに連続 [K][N] double */
void run(int n,const int*I,const int*J,int N,const double*O,const double*H,const double*L,const double*C,const double*EL,const double*w0,double*out,int*days){
 for(int a=0;a<n;a++){int e=I[a]+1;long b=(long)J[a]*N;const double*o=O+b,*l=L+b,*c=C+b,*el=EL+b;double op=o[e];out[a]=NAN;days[a]=0;if(!(op>0))continue;
  double ep=op*1.001,st=ep*.92,hi=op,p[3],q[3],w=w0[I[a]];int m=1,lv=0,due=0,t;p[0]=ep;q[0]=1;double r=NAN;
  #define VAL(x,s) ({double z=0;for(int k=0;k<m;k++)z+=q[k]*((x)*(s)/p[k]-1);z;})
  #define ROOM(x) ({double z=0;for(int k=0;k<m;k++)z+=q[k]*(x)/p[k];.4*(1/w+VAL(x,1.))-z;})
  for(t=e;t<N;t++){double x=c[t];if(isnan(x)){r=VAL(c[t-1],.999);break;}
   if(due){double k=ROOM(o[t]);if(k>due)k=due;if(k>0){p[m]=o[t]*1.001;q[m++]=k;}due=0;}
   if(l[t]<=st){r=VAL(o[t]<st?o[t]:st,.999);break;}
   if(x>hi)hi=x;if(x<el[t]||x<=hi*.85){r=VAL(t+1<N?o[t+1]:x,.999);break;}
   int k=0;double g=round((x/op-1)*1e9)/1e9;if(lv<1&&g>=.1){lv=1;k++;}if(lv<2&&g>=.2&&lv==1){lv=2;k++;}if(k&&ROOM(x)>.02)due=k;}
  if(t>=N)r=VAL(c[N-1],.999);out[a]=r/.08;days[a]=t-e+1;}}
