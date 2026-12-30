#!/bin/sh
# Fail closed if upstream changes its document structure.
set -eu
f="$1"
grep -q '</head>' "$f"
grep -q '<title>[^<]*</title>' "$f"
if grep -q 'annotriqo/theme.css' "$f"; then
  echo 'Theme already installed' >&2
  exit 1
fi
sed -i 's|<title>[^<]*</title>|<title>Annotriqo Studio • Community</title>|;s|<link[^>]*href="https://fonts\.googleapis\.com[^"]*"[^>]*>||g;s|<link[^>]*href="https://fonts\.gstatic\.com[^"]*"[^>]*>||g;s|</head>|<link rel="stylesheet" href="/annotriqo/theme.css"><script defer src="/annotriqo/theme.js"></script></head>|' "$f"
grep -q '/annotriqo/theme.js' "$f"
