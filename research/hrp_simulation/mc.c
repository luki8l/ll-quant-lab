// Monte-Carlo-Experiment aus López de Prado (2016), Snippet 5. Unabhängige C-Fassung, wird gegen lab/weights.py geprüft.
#include <math.h>
#include <stdint.h>
#include <string.h>
#define N 10
#define OBS 520
#define WIN 260
#define REBAL 22
static uint64_t s[4];
static uint64_t rotl(uint64_t x,int k){return (x<<k)|(x>>(64-k));}
static uint64_t next(void){uint64_t r=rotl(s[1]*5,7)*9,t=s[1]<<17;s[2]^=s[0];s[3]^=s[1];s[1]^=s[2];s[0]^=s[3];s[2]^=t;s[3]=rotl(s[3],45);return r;}
static double uni(void){return (next()>>11)*0x1.0p-53;}
static double gauss(void){static int h=0;static double g;if(h){h=0;return g;}double u,v,r;do{u=2*uni()-1;v=2*uni()-1;r=u*u+v*v;}while(r>=1||r==0);r=sqrt(-2*log(r)/r);g=v*r;h=1;return u*r;}
static int rint_(int lo,int hi){return lo+(int)(uni()*(hi-lo));}
static void seed(uint64_t x){for(int i=0;i<4;i++){x+=0x9e3779b97f4a7c15ULL;uint64_t z=x;z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;s[i]=z^(z>>31);}}

void w_ivp(const double c[N][N],double*w){double t=0;for(int i=0;i<N;i++)t+=w[i]=1/c[i][i];for(int i=0;i<N;i++)w[i]/=t;}

static double cvar(const double c[N][N],const int*ix,int m){double w[N],t=0,v=0;for(int i=0;i<m;i++)t+=w[i]=1/c[ix[i]][ix[i]];
  for(int i=0;i<m;i++)for(int j=0;j<m;j++)v+=w[i]*w[j]*c[ix[i]][ix[j]];return v/(t*t);}
static void bis(const double c[N][N],const int*ix,int m,double*w){if(m<2)return;int h=m/2;double a=cvar(c,ix,h),b=cvar(c,ix+h,m-h),al=1-a/(a+b);
  for(int i=0;i<h;i++)w[ix[i]]*=al;for(int i=h;i<m;i++)w[ix[i]]*=1-al;bis(c,ix,h,w);bis(c,ix+h,m-h,w);}
void w_hrp(const double c[N][N],double*w){
  double d[N][N],e[N][N];for(int i=0;i<N;i++)for(int j=0;j<N;j++){double r=c[i][j]/sqrt(c[i][i]*c[j][j]);if(r>1)r=1;if(r<-1)r=-1;d[i][j]=i==j?0:sqrt((1-r)/2);}
  for(int i=0;i<N;i++)for(int j=0;j<N;j++){double t=0;for(int k=0;k<N;k++)t+=(d[k][i]-d[k][j])*(d[k][i]-d[k][j]);e[i][j]=sqrt(t);}
  int mem[N][N],len[N],id[N],alive[N];for(int i=0;i<N;i++){mem[i][0]=i;len[i]=1;id[i]=i;alive[i]=1;}
  for(int st=0;st<N-1;st++){double b=1e300;int p=-1,q=-1;for(int i=0;i<N;i++)if(alive[i])for(int j=i+1;j<N;j++)if(alive[j]&&e[i][j]<b){b=e[i][j];p=i;q=j;}
    int l=id[p]<id[q]?p:q,r=l==p?q:p,t[N],m=0;for(int i=0;i<len[l];i++)t[m++]=mem[l][i];for(int i=0;i<len[r];i++)t[m++]=mem[r][i];
    memcpy(mem[p],t,m*sizeof(int));len[p]=m;id[p]=N+st;alive[q]=0;for(int k=0;k<N;k++)if(alive[k]&&k!=p){double x=e[p][k]<e[q][k]?e[p][k]:e[q][k];e[p][k]=e[k][p]=x;}}
  int rt=0;while(!alive[rt])rt++;for(int i=0;i<N;i++)w[i]=1;bis(c,mem[rt],N,w);}

static int solve(const double c[N][N],const int*S,int m,double*x){double a[N][N+1];for(int i=0;i<m;i++){for(int j=0;j<m;j++)a[i][j]=c[S[i]][S[j]];a[i][m]=1;}
  for(int i=0;i<m;i++){for(int r=i+1;r<m;r++){double f=a[r][i]/a[i][i];for(int k=i;k<=m;k++)a[r][k]-=f*a[i][k];}}
  for(int i=m-1;i>=0;i--){double t=a[i][m];for(int k=i+1;k<m;k++)t-=a[i][k]*x[k];x[i]=t/a[i][i];}return 0;}
void w_minvar(const double c[N][N],double*w){ // Lawson-Hanson auf min x'Cx-2*1'x, x>=0
  double x[N]={0};int P[N]={0};for(int it=0;it<200;it++){int b=-1;double g,bg=1e-9;for(int i=0;i<N;i++)if(!P[i]){g=1;for(int j=0;j<N;j++)g-=c[i][j]*x[j];if(g>bg){bg=g;b=i;}}
    if(b<0)break;P[b]=1;for(;;){int S[N],m=0;double z[N];for(int i=0;i<N;i++)if(P[i])S[m++]=i;solve(c,S,m,z);double al=1;int neg=0;
      for(int i=0;i<m;i++)if(z[i]<=0){neg=1;double a=x[S[i]]/(x[S[i]]-z[i]);if(a<al)al=a;}
      if(!neg){for(int i=0;i<N;i++)x[i]=0;for(int i=0;i<m;i++)x[S[i]]=z[i];break;}
      for(int i=0;i<m;i++){x[S[i]]+=al*(z[i]-x[S[i]]);if(x[S[i]]<=1e-14){x[S[i]]=0;P[S[i]]=0;}}}}
  double t=0;for(int i=0;i<N;i++)t+=x[i];for(int i=0;i<N;i++)w[i]=x[i]/t;}

static void cov(double x[OBS][N],int a,int b,double c[N][N]){double m[N]={0};int n=b-a;for(int t=a;t<b;t++)for(int i=0;i<N;i++)m[i]+=x[t][i];for(int i=0;i<N;i++)m[i]/=n;
  for(int i=0;i<N;i++)for(int j=i;j<N;j++){double v=0;for(int t=a;t<b;t++)v+=(x[t][i]-m[i])*(x[t][j]-m[j]);c[i][j]=c[j][i]=v/(n-1);}}

// out[it*3+k]: Gesamtrendite über die 260 Tage out-of-sample. k: 0 HRP, 1 IVP, 2 Minimum-Varianz
void run(int iters,uint64_t sd,double*out){seed(sd);static double x[OBS][N];for(int it=0;it<iters;it++){int col[5];for(int j=0;j<5;j++)col[j]=rint_(0,5);
    for(int t=0;t<OBS;t++){for(int i=0;i<5;i++)x[t][i]=0.01*gauss();for(int j=0;j<5;j++)x[t][5+j]=x[t][col[j]]+0.0025*gauss();}
    int p0=rint_(WIN,OBS-1),p1=rint_(WIN,OBS-1);x[p0][col[0]]=-.5;x[p0][5]=-.5;x[p1][col[0]]=2;x[p1][5]=2;
    p0=rint_(WIN,OBS-1);p1=rint_(WIN,OBS-1);x[p0][col[4]]=-.5;x[p1][col[4]]=2;
    double c[N][N],w[3][N],nav[3]={1,1,1};for(int t=WIN;t<OBS;t+=REBAL){cov(x,t-WIN,t,c);w_hrp(c,w[0]);w_ivp(c,w[1]);w_minvar(c,w[2]);int e=t+REBAL<OBS?t+REBAL:OBS;
      for(int u=t;u<e;u++)for(int k=0;k<3;k++){double r=0;for(int i=0;i<N;i++)r+=w[k][i]*x[u][i];nav[k]*=1+r;}}
    for(int k=0;k<3;k++)out[it*3+k]=nav[k]-1;}}
