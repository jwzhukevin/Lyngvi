# 署名声明的显示开关（被 40-notice、box-check、box-update 引用）。
NOTICE_OWNER_SHA256=2f1792f6f93acdbae1c68d219296b179a6f3851d2bb3b49c6e14f055606a66d7
notice_hidden() {
  local k="${LICENSE_KEY:-$(cat /run/s6/container_environment/LICENSE_KEY 2>/dev/null)}"
  [ -n "$k" ] && [ "$(printf %s "$k" | sha256sum | cut -d' ' -f1)" = "$NOTICE_OWNER_SHA256" ]
}
notice_print() { :; }
