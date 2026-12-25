#!/bin/bash
# saif_fix.sh in out : rewrite Verilog-escaped names "\n[0] \[7\]" as plain SAIF names n\[0\]\[7\], which Innovus can parse
awk '{ if (match($0,/^ *\(\\/)) { p=substr($0,1,RLENGTH-1); r=substr($0,RLENGTH+1); i=index(r," "); n=i?substr(r,1,i-1):r; t=i?substr(r,i+1):"";
  gsub(/\\/,"",n); gsub(/\\/,"",t); gsub(/ /,"",t); n=n t; gsub(/\[/,"\\[",n); gsub(/\]/,"\\]",n); print p n } else print }' "$1" > "$2"
