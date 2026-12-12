# Stack tests

## A: img + br, one paragraph
<p><img src="test/top.svg" width="100%"><br><img src="test/mid.svg" width="100%"><br><img src="test/bot.svg" width="100%"></p>

## B: linked images, one paragraph
<p><a href="https://example.com"><img src="test/top.svg" width="100%"></a><br><a href="https://example.com"><img src="test/mid.svg" width="100%"></a><br><a href="https://example.com"><img src="test/bot.svg" width="100%"></a></p>

## C: picture elements, one div
<div><picture><img src="test/top.svg" width="100%"></picture><picture><img src="test/mid.svg" width="100%"></picture><picture><img src="test/bot.svg" width="100%"></picture></div>

## D: images with no br, one paragraph
<p><img src="test/top.svg" width="100%"><img src="test/mid.svg" width="100%"><img src="test/bot.svg" width="100%"></p>
