# GoldCage 桌面镜像：Debian + XFCE 桌面（Selkies 串流，浏览器访问）
# 预装：Claude 桌面版（官方 apt 源）、Google Chrome（arm64 无官方包时退回 Chromium）、
#       中文字体、fcitx5（已安装，默认不启动）、gnome-keyring（保存 Claude 登录状态）、ssh 客户端、keysync 输入法模块
ARG BASE_IMAGE=lscr.io/linuxserver/webtop:debian-xfce

# --- 编译 keysync GTK 输入法模块（防丢字，原理见 keysync/im-keysync.c 开头注释）---
# 用同一个底座编译，保证和运行时的 GTK 版本一致；编译工具只留在这一阶段，不进最终镜像
# 构建缓存键：e4lpDJndLrgPtYbLi6bYfkdo
FROM ${BASE_IMAGE} AS keysync
RUN set -eux; \
    retry() { n=0; until "$@"; do n=$((n+1)); [ "$n" -ge 3 ] && return 1; sleep 2; done; }; \
    retry apt-get update; \
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        gcc libc6-dev pkg-config libgtk-3-dev
COPY keysync/im-keysync.c /src/
RUN gcc -shared -fPIC -O2 -Wall -Werror -o /src/im-keysync.so /src/im-keysync.c \
        $(pkg-config --cflags --libs gtk+-3.0 x11)

# --- 编译 smarttasklist 面板插件（自适应宽度任务栏 + 原生亮色右键菜单 + 平滑滚轮）---
FROM ${BASE_IMAGE} AS smarttasklist
RUN set -eux; \
    retry() { n=0; until "$@"; do n=$((n+1)); [ "$n" -ge 3 ] && return 1; sleep 2; done; }; \
    retry apt-get update; \
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        gcc libc6-dev pkg-config libxfce4panel-2.0-dev libxfce4windowing-0-dev libxfce4ui-2-dev libgtk-3-dev
COPY smarttasklist/smarttasklist.c smarttasklist/tasklist_layout.h /src/
RUN gcc -shared -fPIC -O2 -Wall -Wextra -Werror -o /src/libsmarttasklist.so /src/smarttasklist.c \
        $(pkg-config --cflags --libs libxfce4panel-2.0 libxfce4windowing-0 libxfce4windowingui-0 gtk+-3.0)


FROM ${BASE_IMAGE}
LABEL org.opencontainers.image.title="Lyngvi" \
      org.opencontainers.image.description="Isolated Linux desktop workspace in Docker (based on GoldCage)" \
      org.opencontainers.image.licenses="PolyForm-Noncommercial-1.0.0"
ARG CLAUDE_KEY_FPR=31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE
ENV TZ=America/New_York \
    LANG=en_US.UTF-8 \
    LC_ALL=en_US.UTF-8 \
    LANGUAGE=en_US:en \
    GTK_IM_MODULE=keysync
RUN set -eux; \
    printf 'Acquire::Retries "5";\nAcquire::http::Pipeline-Depth "0";\n' > /etc/apt/apt.conf.d/80retries; \
    retry() { n=0; until "$@"; do n=$((n+1)); [ "$n" -ge 3 ] && return 1; sleep 2; done; }; \
    retry apt-get update; \
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        tzdata locales \
        ca-certificates curl gnupg sudo openssh-client jq procps iproute2 \
        fonts-noto-cjk fonts-noto-color-emoji \
        fcitx5 fcitx5-chinese-addons fcitx5-frontend-gtk3 fcitx5-frontend-gtk4 \
        fcitx5-frontend-qt5 fcitx5-config-qt im-config \
        gnome-keyring libsecret-1-0 libsecret-tools dbus-x11 xfce4-terminal; \
    \
    # --- 固定时区、地区与语言为美国纽约 (America/New_York / en_US.UTF-8) ---
    ln -snf /usr/share/zoneinfo/America/New_York /etc/localtime; \
    echo "America/New_York" > /etc/timezone; \
    sed -i 's/^# *en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen; \
    locale-gen en_US.UTF-8; \
    update-locale LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8 LANGUAGE=en_US:en
RUN set -eux; \
    retry() { n=0; until "$@"; do n=$((n+1)); [ "$n" -ge 3 ] && return 1; sleep 2; done; }; \
    # --- Claude 桌面版官方 apt 源（校验签名指纹）---
    retry curl -fsSLo /usr/share/keyrings/claude-desktop-archive-keyring.asc \
        https://downloads.claude.ai/claude-desktop/key.asc; \
    gpg --show-keys --with-colons /usr/share/keyrings/claude-desktop-archive-keyring.asc \
        | grep -q "fpr:::::::::${CLAUDE_KEY_FPR}:"; \
    echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/claude-desktop-archive-keyring.asc] https://downloads.claude.ai/claude-desktop/apt/stable stable main" \
        > /etc/apt/sources.list.d/claude-desktop.list; \
    \
    # --- Google Chrome 官方 apt 源 ---
    retry curl -fsSL https://dl.google.com/linux/linux_signing_key.pub \
        | gpg --dearmor -o /usr/share/keyrings/google-chrome.gpg; \
    echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/google-chrome.gpg] https://dl.google.com/linux/chrome/deb/ stable main" \
        > /etc/apt/sources.list.d/google-chrome.list; \
    \
    retry apt-get update; \
    # 不装推荐包：Cowork 需要的 QEMU/KVM 在容器里用不了
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends claude-desktop; \
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y google-chrome-stable \
        || retry env DEBIAN_FRONTEND=noninteractive apt-get install -y chromium; \
    \
    # 固定、与真机无关的 machine-id
    echo "c1a0deb0c1a0deb0c1a0deb0c1a0deb0" > /etc/machine-id; \
    mkdir -p /var/lib/dbus; cp /etc/machine-id /var/lib/dbus/machine-id; \
    \
    apt-get clean; rm -rf /var/lib/apt/lists/*

# keysync 输入法模块：装进 GTK 3 模块目录并登记；ENV GTK_IM_MODULE=keysync 让所有 GTK 程序
# （Chrome、Claude 桌面版、终端）使用它。它不是中文输入法，也不起任何进程。
COPY --from=keysync /src/im-keysync.so /tmp/im-keysync.so
RUN set -eux; \
    dir="$(ls -d /usr/lib/*/gtk-3.0/3.0.0/immodules | head -n1)"; \
    install -m 644 /tmp/im-keysync.so "$dir/im-keysync.so"; rm -f /tmp/im-keysync.so; \
    "$(ls /usr/lib/*/libgtk-3-0*/gtk-query-immodules-3.0 | head -n1)" --update-cache; \
    grep -q '"keysync"' "$dir/../immodules.cache"

# 桌面会话入口：底座原来的 startwm.sh 改名保留，由本仓库的 startwm.sh 先清理环境变量再调用它
RUN test -f /defaults/startwm.sh && mv /defaults/startwm.sh /defaults/startwm.base.sh
COPY root/ /
RUN set -eux; \
    find /custom-cont-init.d /usr/local/bin /defaults/startwm.sh -type f \
        -exec sed -i 's/\r$//' {} + -exec chmod 755 {} +; \
    # Debian 官方源改走 HTTPS 并停用 deb-src：构建时经宿主机代理访问明文 HTTP 源会间歇 502 Bad Gateway
    if [ -f /etc/apt/sources.list ]; then \
        sed -i -E 's#^deb-src #\# deb-src #; s#http://deb\.debian\.org#https://deb.debian.org#g; s#http://security\.debian\.org#https://security.debian.org#g' /etc/apt/sources.list; \
        grep -E '^deb ' /etc/apt/sources.list; \
    fi

# 网页客户端的两份副本（40-notice 启动时选用其中一份）：
# - web-fixed：在页面最前面固定像素密度，浏览器拖到不同显示器上时，远程桌面的分辨率和界面大小保持不变
# - web-notice：web-fixed 的副本（署名片已移除）
# 交互式终端的署名：bash.bashrc 读取 /etc/profile.d/zz-notice.sh（启用时才存在）
RUN set -eux; \
    cp -a /usr/share/selkies/web /usr/share/selkies/web-fixed; \
    perl -0pi -e 'BEGIN { local $/; open my $f, "<", "/usr/local/share/notice/dpr-snippet.html" or die; $s = <$f> } s#<head>#<head>$s#' \
        /usr/share/selkies/web-fixed/index.html; \
    grep -q '/\*dpr\*/' /usr/share/selkies/web-fixed/index.html; \
    cp -a /usr/share/selkies/web-fixed /usr/share/selkies/web-notice; \
    perl -0pi -e 'BEGIN { local $/; open my $f, "<", "/usr/local/share/notice/web-snippet.html" or die; $s = <$f> } s#</body>#$s</body>#' \
        /usr/share/selkies/web-notice/index.html; \
    grep -q gc-notice /usr/share/selkies/web-notice/index.html; \
    printf '\n[ -r /etc/profile.d/zz-notice.sh ] && . /etc/profile.d/zz-notice.sh\n' >> /etc/bash.bashrc

# ===== AI 工具不在镜像里：Antigravity IDE / agy / Claude Code 全部安装在持久层 /config（自更新），镜像只固定 Chrome 等基础组件 =====
# ===== 容器内 SSH 服务端（让宿主机 WSL / Windows 用 ssh 登录容器做环境配置） =====
# 只装 openssh-server；服务由 root/etc/s6-overlay/s6-rc.d/svc-sshd 启动，配置在 sshd_config.d/10-goldcage.conf
RUN apt-get update && apt-get install -y --no-install-recommends openssh-server \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# ===== AI 工具入口：镜像只放指向持久层 /config 的软链（桌面会话 PATH 不含 /config/.local/bin，图标/脚本用裸命令即可找到）；程序本体在 /config，自更新 =====
RUN ln -s /config/.local/bin/antigravity-ide /usr/local/bin/antigravity-ide \
    && ln -s /config/.local/bin/agy /usr/local/bin/agy \
    && ln -s /config/.local/bin/claude /usr/local/bin/claude \
    && ln -s /config/.local/bin/agy-update /usr/local/bin/agy-update \
    && ln -s /config/.local/bin/box-agy-update /usr/local/bin/box-agy-update

ARG UPGRADE_STAMP=2026-12-25
# ===== 美化主题/字体/面板依赖 + 升级浏览器与 Claude Desktop =====
RUN set -eux; \
    retry() { n=0; until "$@"; do n=$((n+1)); [ "$n" -ge 3 ] && return 1; sleep 2; done; }; \
    retry apt-get update; \
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        python3-gi gir1.2-gtk-3.0 \
        orchis-gtk-theme papirus-icon-theme bibata-cursor-theme \
        fonts-jetbrains-mono xfce4-whiskermenu-plugin; \
    pkgs=""; \
    for p in google-chrome-stable chromium claude-desktop; do \
        if dpkg -s "$p" >/dev/null 2>&1; then pkgs="$pkgs $p"; fi; \
    done; \
    if [ -n "$pkgs" ]; then \
        retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --only-upgrade $pkgs; \
    fi; \
    apt-get clean; rm -rf /var/lib/apt/lists/*

# ===== SVG 图标渲染 + SSH 配置行尾清理 + 缓存卷权限修复 =====
RUN set -eux; \
    retry() { n=0; until "$@"; do n=$((n+1)); [ "$n" -ge 3 ] && return 1; sleep 2; done; }; \
    retry apt-get update; \
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends librsvg2-common; \
    /usr/lib/*/gdk-pixbuf-2.0/gdk-pixbuf-query-loaders --update-cache || true; \
    gtk-update-icon-cache -f /usr/share/icons/Papirus-Dark /usr/share/icons/Papirus 2>/dev/null || true; \
    sed -i 's/\r$//' /etc/ssh/sshd_config.d/10-goldcage.conf; \
    sed -i 's|chown -R "\$U:\$U" "\$H/.config" "\$H/.local"|mkdir -p "$H/.cache"; chown -R "$U:$U" "$H/.config" "$H/.local" "$H/.cache"|' /custom-cont-init.d/30-user-setup; \
    apt-get clean; rm -rf /var/lib/apt/lists/*

# ===== 单源头像/壁纸/标题 + 自适应任务栏 + 亮色菜单图标 =====
COPY --from=smarttasklist /src/libsmarttasklist.so /usr/lib/x86_64-linux-gnu/xfce4/panel/plugins/libsmarttasklist.so
COPY smarttasklist/smarttasklist.desktop /usr/share/xfce4/panel/plugins/smarttasklist.desktop
COPY smarttasklist/sync_avatar.py /usr/local/bin/sync-avatar
COPY smarttasklist/fix_icons.py /tmp/fix_icons.py
COPY smarttasklist/default-background.jpg /usr/local/share/lyngvi-defaults/background.jpg
COPY smarttasklist/default-avatar.jpg /usr/local/share/lyngvi-defaults/avatar.jpg
RUN set -eux; \
    rm -f /usr/local/share/notice/wallpaper.jpg \
          /usr/share/backgrounds/desktop/wallpaper.jpg \
          /usr/share/selkies/web/icon*.png /usr/share/selkies/web/favicon.ico \
          /usr/share/selkies/www/icon*.png /usr/share/selkies/www/favicon.ico \
          /usr/share/selkies/web-notice/icon*.png /usr/share/selkies/web-notice/favicon.ico \
          /usr/share/selkies/web-fixed/icon*.png /usr/share/selkies/web-fixed/favicon.ico; \
    printf '#!/usr/bin/with-contenv bash\n/usr/local/bin/sync-avatar || true\n' > /custom-cont-init.d/35-avatar-sync; \
    chmod 755 /custom-cont-init.d/35-avatar-sync /usr/lib/x86_64-linux-gnu/xfce4/panel/plugins/libsmarttasklist.so /usr/local/bin/sync-avatar; \
    chmod 644 /usr/share/xfce4/panel/plugins/smarttasklist.desktop /usr/local/share/lyngvi-defaults/background.jpg /usr/local/share/lyngvi-defaults/avatar.jpg; \
    python3 /tmp/fix_icons.py; \
    rm -f /tmp/fix_icons.py; \
    /usr/local/bin/sync-avatar; \
    chmod -R a+r /usr/share/selkies /usr/share/backgrounds /usr/local/share/notice 2>/dev/null || true
