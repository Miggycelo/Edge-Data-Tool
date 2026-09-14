#!/usr/bin/env bash
# Bundles the modular web/ source (index.html + css/ + js/ + libs/) into one
# self-contained "Edge Data Tool.html" file at the project root, so the tool
# can be shared as a single file instead of the whole folder.
#
# Run this after editing anything under web/ to regenerate the shareable copy.
set -euo pipefail
cd "$(dirname "$0")"

OUT="../Edge Data Tool.html"

LIBS=(
  libs/xlsx.full.min.js
  libs/chart.umd.min.js
  libs/luxon.min.js
  libs/chartjs-adapter-luxon.umd.min.js
  libs/chartjs-plugin-annotation.min.js
  libs/hammer.min.js
  libs/chartjs-plugin-zoom.min.js
)

APP_JS=(
  js/eventTags.js
  js/dateUtils.js
  js/xlsxExport.js
  js/summary.js
  js/delayAnalysis.js
  js/charts.js
  js/converterTab.js
  js/analyzerTab.js
  js/app.js
)

FAVICON_B64=$(base64 -w0 favicon.ico)

# Body markup, minus the closing <script src=...> block (those get inlined below).
BODY=$(awk '/^<body>$/{flag=1} flag{print} /^<script src="libs\/xlsx/{exit}' index.html | sed '$d')

{
  echo '<!doctype html>'
  echo '<html lang="en">'
  echo '<head>'
  echo '<meta charset="utf-8" />'
  echo '<meta name="viewport" content="width=device-width, initial-scale=1" />'
  echo '<title>Edge Data Tool</title>'
  echo "<link rel=\"icon\" href=\"data:image/x-icon;base64,${FAVICON_B64}\" />"
  echo '<style>'
  cat css/styles.css
  echo '</style>'
  echo '</head>'
  echo "$BODY"
  for f in "${LIBS[@]}" "${APP_JS[@]}"; do
    echo '<script>'
    cat "$f"
    echo '</script>'
  done
  echo '</body>'
  echo '</html>'
} > "$OUT"

echo "Wrote $OUT ($(du -h "$OUT" | cut -f1))"
