set -e
cd "$(dirname "$0")"
rm -rf ../dist/site
mkdir -p ../dist/site/dist
cp index.html ../dist/site/
cp -R ../font/licenses share ../dist/site/
cp ../dist/books.js ../dist/words.js ../dist/BibleFont*.otf ../dist/BibleFont*.woff2 ../dist/site/dist/
cf deploy ../dist/site "$@"
