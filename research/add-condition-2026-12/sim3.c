#include <math.h>
/* perm[K][N]: その日の終値で足してよいか。W: 届いてから待つ日数(0=その日だけ) smode: 足した後の損切り 0そのまま 1買値 2足した値の-8% 3平均の買値 4 足した値-8%と買値の高い方 */
void run(int n,const int*I,const int*J,int N,const double*O,const double*H,const double*L,const double*C,const double*EL,const double*w0,const unsigned char*P1,const unsigned char*P2,double x1,double x2,double s1,double s2,int W,double keep,int smode,double*out,double*addr,int*nadd,int*d1){
 for(int a=0;a<n;a++){int e=I[a]+1;long b=(long)J[a]*N;const double*o=O+b,*l=L+b,*c=C+b,*el=EL+b;const unsigned char*p1=P1+b,*p2=P2+b;double op=o[e];out[a]=NAN;addr[a]=0;nadd[a]=0;d1[a]=-1;if(!(op>0))continue;
  double ep=op*1.001,st=ep*.92,hi=op,p[3],q[3],w=w0[I[a]];int m=1,t;p[0]=ep;q[0]=1;double r=NAN,due=0,xp=NAN;int h1=-1,h2=-1,done1=0,done2=0;
  #define VAL(x,s) ({double z=0;for(int k=0;k<m;k++)z+=q[k]*((x)*(s)/p[k]-1);z;})
  #define ROOM(x) ({double z=0;for(int k=0;k<m;k++)z+=q[k]*(x)/p[k];.4*(1/w+VAL(x,1.))-z;})
  #define END(x) {xp=(x)*.999;r=VAL(x,.999);}
  for(t=e;t<N;t++){double x=c[t];if(isnan(x)){END(c[t-1]);break;}
   if(due>0){double k=ROOM(o[t]);if(k>due)k=due;if(k>0){p[m]=o[t]*1.001;q[m++]=k;nadd[a]++;
     if(smode==1&&ep>st)st=ep;if(smode==2&&p[m-1]*.92>st)st=p[m-1]*.92;if(smode==3){double u=0,v=0;for(int k2=0;k2<m;k2++){u+=q[k2];v+=q[k2]/p[k2];}double av=u/v;if(av>st)st=av;}if(smode==4){double z=fmax(ep,p[m-1]*.92);if(z>st)st=z;}}due=0;}
   if(l[t]<=st){END(o[t]<st?o[t]:st);break;}
   if(x>hi)hi=x;if(x<el[t]||x<=hi*.85){END(t+1<N?o[t+1]:x);break;}
   double g=round((x/op-1)*1e9)/1e9;if(h1<0&&g>=x1)h1=t;if(h2<0&&g>=x2)h2=t;double k=0;
   if(!done1&&h1>=0){if(t-h1<=W){if(p1[t]&&g>=keep){done1=1;k+=s1;if(d1[a]<0)d1[a]=t-e;}}else done1=1;}
   if(!done2&&h2>=0){if(t-h2<=W){if(p2[t]&&g>=keep){done2=1;k+=s2;if(d1[a]<0)d1[a]=t-e;}}else done2=1;}
   if(k>0&&ROOM(x)>.02)due=k;}
  if(t>=N)END(c[N-1]);out[a]=r/.08;double z=0;for(int k=1;k<m;k++)z+=q[k]*(xp/p[k]-1);addr[a]=z/.08;}}
