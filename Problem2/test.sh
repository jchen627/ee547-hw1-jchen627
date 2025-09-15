#!/bin/bash
set -e

# Test 1: Machine Learning
./run.sh "cat:cs.LG" 5 output_ml/

# Test 2: Author
./run.sh "au:LeCun" 3 output_author/

# Test 3: Title keyword
./run.sh "ti:transformer" 10 output_title/

# Test 4: Complex query (example timeframe)
./run.sh "cat:cs.LG AND ti:transformer" 5 output_complex/

echo "✅ Test completed. Check output_* directories."
