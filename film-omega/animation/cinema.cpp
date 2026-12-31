#include <opencv2/imgproc.hpp>
#include <opencv2/imgcodecs.hpp>
#include <iostream>
using namespace cv;
using namespace std;
int main(){
setNumThreads(1);
Mat w=imread("wings.png",-1);cerr<<w.size()<<" "<<w.channels()<<endl;
for(int p=1;p<=48;p++){
 Mat a=imread(format("../images/%02d.%s",p,p<=8?"jpg":"png"));cerr<<p<<" "<<a.size()<<endl;
 resize(a,a,{836,470},0,0,INTER_AREA);Mat g=a.clone();
 for(int x=0;x<a.cols;x+=50)line(g,{x,0},{x,470},Scalar(197,140,90));
 for(int y=0;y<a.rows;y+=50)line(g,{0,y},{836,y},Scalar(197,140,90));
 addWeighted(g,.26,a,.74,0,a);
 for(int x=0;x<a.cols;x+=100)for(int y=0;y<a.rows;y+=100)putText(a,format("%d,%d",x,y),{x+2,y+10},FONT_HERSHEY_PLAIN,.61,Scalar(206,220,224),1,LINE_AA);
 imwrite(format("output/layout/%02d.jpg",p),a,{IMWRITE_JPEG_QUALITY,83});
}
}