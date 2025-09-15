Jiaxing Chen
jchen627@usc.edu





I cant use realpath on my pc, because I am using windows computer, and in the Windows Git Bash / MSYS2 environment, the realpath command isn’t installed by default
so I used pwd in some places




for problem 1 I tested ./build.sh
./run.sh test_urls.txt output/

for problem 2 I tested  ./build.sh   ./run.sh "cat:cs.LG" 10 output/   
./run.sh "cat:cs.LG" 5 output_ml/
./run.sh "au:LeCun" 3 output_author/
./run.sh "ti:transformer" 10 output_title/
./run.sh "cat:cs.LG AND ti:transformer AND submittedDate:[202301010000 TO 202312312359]" 5 outp



for problem 3
I tested    ./run_pipeline.sh https://www.example.com
./run_pipeline.sh https://www.example.com https://www.wikipedia.org https://httpbin.org/html



If you run this project on Windows using Git Bash like me, you may see errors like:

ls: E:/Git/data: No such file or directory


The easiest way: add these environment variables before any docker command:

MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' docker run ...

