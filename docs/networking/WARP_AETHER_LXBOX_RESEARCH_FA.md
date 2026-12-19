# پژوهش عمیق WARP، Aether Android و L×Box برای HyprDesk

**وضعیت:** پژوهش معماری و طراحی ادغام؛ هنوز به معنی اضافه شدن موتور یا اتصال واقعی به HyprDesk نیست.  
**بازبینی:** ۱۹ دسامبر ۲۰۲۶. نسخه‌ها و قابلیت‌های مخزن upstream ممکن است بعداً تغییر کنند.

## خلاصه تصمیم

این دو پروژه به دو نیاز جدا جواب می‌دهند و نباید یکی را جایگزین دیگری فرض کرد:

- **Aether Android** یک کلاینت تخصصی Cloudflare WARP و ابزار انتخاب/کشف مسیر در شبکه‌های محدود است. مزیت اصلی‌اش endpoint discovery، Smart Auto، چند carrier و pipeline داخلی Android VPN → HEV → SOCKS → Aether engine است.
- **L×Box** یک کلاینت عمومی Sing-box برای Android است؛ WARP فقط یکی از outboundهاست و کنار VLESS/REALITY، Hysteria2، TUIC، AmneziaWG، XHTTP، DNS، routing، چند hop و مانیتورینگ قرار می‌گیرد.
- **برای HyprDesk در Arch/Hyprland، توصیه اولیه:** یک engine adapter با Sing-box به عنوان موتور چندپروتکلی پایه؛ سپس WARP/MASQUE را به عنوان پروفایل/Outbound واقعی و یک لایه «WARP Smart Route» جداگانه برای قابلیت‌های اختصاصی Aether ارزیابی کنیم. Aether را فقط پس از بررسی سازگاری Linux، API/CLI، مجوز و قابلیت TUN/proxy به عنوان engine مستقل بررسی کنیم. کد Android UI یا Android VPNService را مستقیماً در رابط دسکتاپ Linux کپی نکنیم.
- L×Box خود اپلیکیشن Android و فورک Sing-box است؛ استفاده از سورس/فورک آن به معنای آوردن UI اندروید به Linux نیست. باید core، patchها، build/release و license را مستقل ارزیابی کرد.

## Cloudflare WARP: واقعاً چه می‌کند؟

WARP یک تونل رمزگذاری‌شده از دستگاه به شبکه Cloudflare است؛ Cloudflare سپس ترافیک را به مقصد اینترنت می‌رساند. این سرویس **سرور شخصی، خروجی کشور دلخواه، یا anonymity network نیست**. Cloudflare تصریح می‌کند WARP برای ناشناس‌سازی و جعل موقعیت کشور طراحی نشده است. از نظر محصولی، مزیتش تونل به شبکه Cloudflare و مسیر‌دهی/حفاظت اتصال است، نه اینکه خودبه‌خود همه محدودیت‌های مقصد یا IP را حل کند.

WARP consumer با Cloudflare Zero Trust/Cloudflare One یکی نیست. Zero Trust می‌تواند policy سازمانی، Gateway، ثبت دستگاه و private network داشته باشد؛ در طراحی اپ باید Consumer/Zero Trust، registration، credentials، DNS و profile را از هم جدا کرد. حالت‌های رسمی WARP شامل DNS-only و Traffic+DNS است. کلاینت رسمی فعلی از MASQUE به عنوان پیش‌فرض و WireGuard هم پشتیبانی می‌کند. منبع: [Cloudflare WARP modes](https://developers.cloudflare.com/warp-client/warp-modes/)، [Cloudflare One Client](https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/).

## Aether Android — ساختار و قابلیت‌ها

مخزن: [QW-AI-Code/Aether](https://github.com/QW-AI-Code/Aether)  
راهنمای موتور: [Aether engine docs](https://github.com/QW-AI-Code/Aether/tree/main/native/aether/Docs)  
امنیت: [Audit 1.2.2](https://github.com/QW-AI-Code/Aether/blob/main/docs/SECURITY_AUDIT_1.2.2.md)، [Audit 1.2.3](https://github.com/QW-AI-Code/Aether/blob/main/docs/SECURITY_AUDIT_1.2.3.md)  
مجوز اصلی مخزن: AGPL-3.0-or-later؛ وابستگی‌ها مجوزهای مستقل دارند.

### معماری داخلی Android

pipeline گزارش‌شده:
`Android VPN/TUN → hev-socks5-tunnel → localhost SOCKS5 → Aether engine → Cloudflare WARP`

این طراحی به موتور اجازه می‌دهد به جای ایجاد TUN لینوکسی و دسترسی root، بسته‌های گرفته‌شده از Android VPNService را به هسته user-space بدهد. نکته کلیدی: **Aether engine به تنهایی local SOCKS5 proxy می‌دهد؛ اپ Android و HEV هستند که آن را به VPN کل دستگاه تبدیل می‌کنند.** این الگو برای Linux قابل اقتباس مفهومی است، اما Android VPNService و مجوزهای آن را نمی‌توان همان‌طور در محیط دسکتاپ Linux استفاده کرد.

### Engine و Transportها

مستندات Aether موارد زیر را نشان می‌دهد:
- MASQUE روی HTTP/3 (QUIC/UDP)
- MASQUE روی HTTP/2 (TCP carrier در صورت پشتیبانی)
- WireGuard
- Gool: WireGuard داخل MASQUE برای hop/exit متفاوت
- Nested WireGuard / chainهای خاص
- endpoint discovery و validation مبتنی بر عبور واقعی data-plane، نه صرفاً پاسخ handshake
- upstream proxy، routing، DNS و modeهای Tor/Psiphon/Lantern در برخی نسخه‌های Android

این‌ها قابلیت‌های مخزن/نسخه‌اند، نه تضمین اینکه هر mode در Linux build یا CLI موجود باشد. هر مورد باید با commit/version و platform build تطبیق داده شود.

### Smart Auto و انتخاب Endpoint

Aether از route discovery و آزمون واقعی مسیر استفاده می‌کند. release notes جدید از رقابت هم‌زمان laneهای WireGuard و MASQUE، تأیید route با عبور data-plane، سنجش latency/download/upload و overhead-aware ranking، نگهداری نتایج به تفکیک شبکه و ترتیب تطبیق carrier با شرایط شبکه حرف می‌زند. این از «فقط ping کردن IP و انتخاب کمترین latency» دقیق‌تر است.

طرح قابل اقتباس برای HyprDesk:
1. شبکه را با شناسه‌ای غیرحساس (نوع interface، DNS/route وضعیت، captive portal، وضعیت IPv4/IPv6) دسته‌بندی کنیم.
2. endpointها را در محدوده و rate-limit مشخص probe کنیم.
3. handshake موفق را به تنهایی موفقیت اعلام نکنیم؛ درخواست data-plane از داخل تونل انجام شود.
4. مسیرهای قابل استفاده را با RTT، throughput کوتاه، loss، overhead و زمان اتصال رتبه‌بندی کنیم.
5. شکست و موفقیت را per-network cache کنیم؛ cache فقط ترتیب تلاش‌ها را تغییر دهد، نه اینکه مسیر را بی‌بررسی دائمی معتبر فرض کند.
6. هر scan قابل لغو باشد، سقف زمان/حجم داشته باشد و Diagnostics اطلاعات حساس را redaction کند.

از نظر حریم خصوصی، endpoint scan باید شفاف باشد: چه IPهایی probe می‌شوند، چند درخواست، چه مدت، چه logهایی نگهداری می‌شوند و آیا telemetry بیرونی وجود دارد. خوداظهاری release notes یا audit را باید با سورس، build reproducibility و رفتار runtime جداگانه راستی‌آزمایی کرد.

### تنظیمات مهم Aether که باید در مدل محصول دیده شوند

| گروه | تنظیم | معنای عملی / ریسک |
|---|---|---|
| Protocol | Smart / MASQUE / WireGuard / Gool / MASQUE×2 | Smart انتخاب خودکار؛ حالت دستی برای debug و شبکه خاص. Gool و چند hop latency/overhead و خروجی را عوض می‌کنند. |
| Scan | Turbo / Balanced / Thorough / Stealth / Ironclad | سرعت/عمق/ترافیک probe؛ نام presetها به معنی تضمین ضد DPI نیست. |
| Endpoint | Auto، manual endpoint، scan range | manual فقط برای کاربر پیشرفته؛ endpoint غلط یا stale اتصال را خراب می‌کند. |
| IP family | IPv4 / IPv6 / both | خانواده IP endpoint؛ با سیاست IPv6 ترافیک سیستم اشتباه نشود. |
| Noize | Off / Light / Firewall / Balanced / GFW / Aggressive | padding/reshape برای کاهش fingerprint؛ هزینه CPU/حجم/latency و احتمال ناکارآمدی. نام پروفایل، تضمین مقابله با فایروال خاص نیست. |
| MASQUE carrier | H3/QUIC، H2/TCP | H3 معمولاً UDP؛ H2 برای شبکه‌های UDP-blocked مفید است، فقط اگر engine/server آن را پشتیبانی کنند. |
| TLS | fragmentation، ECH | تغییر رفتار ClientHello/پوشاندن SNI در شرایط سازگار؛ ECH به DNS/config و پشتیبانی endpoint وابسته است و باید اختیاری و قابل diagnose باشد. |
| Tunnel | MTU، keepalive، reconnect | MTU پایین‌تر ممکن است fragmentation را کم کند ولی throughput را کاهش دهد؛ keepalive مصرف و پایداری را تغییر می‌دهد. |
| Route | app split tunnel، domain/IP rules | استثناهای route باید با DNS و IPv6 هماهنگ شوند؛ لیست برنامه Android معادل process routing در Linux نیست. |
| Safety | kill switch، IPv6 leak protection | باید واقعاً route/firewall enforce شود؛ UI toggle به تنهایی حفاظت نیست. |
| Proxy | local proxy mode | فقط برنامه‌های proxy-aware؛ این حالت VPN سیستم نیست. |
| Sharing | Wi-Fi/hotspot HTTP/SOCKS/PAC | یک gateway محلی می‌سازد؛ احراز هویت، LAN exposure، firewall و خاموش شدن sharing مهم‌اند. |
| Zero Trust | org enrollment، service token / e-mail / enrollment | consumer WARP را با سازمانی قاطی نکن؛ token را در argv/log/plain config ذخیره نکن. |
| Diagnostics | core log level، encrypted local logs | log باید secret/IP/token را redacted کند و سطح verbose قابل محدودکردن باشد. |

### امنیت و اعتماد به Audit

Aether 1.2.2 audit ادعا می‌کند کلید خصوصی تونل در engine تولید می‌شود، TLS certificate/hostname validation استاندارد حفظ شده، و update درون‌برنامه‌ای حذف شده؛ اما مخزن دارای CI signing keystore عمومی/شناخته‌شده به عنوان trade-off مستند است. این «PASS» خود پروژه است، نه ممیزی مستقل شخص ثالث و نه گواهی امنیتی.

Audit 1.2.3 امتیاز 88/100 و scope مشخص Android wrapper و core upgrade را گزارش می‌کند. باید:
- audit را به‌عنوان ورودی بررسی ببینیم، نه اثبات قطعی.
- CI signing key عمومی را از release key شخصی جدا کنیم.
- dependency/license/security notices را حفظ کنیم.
- upstream core، APK، reproducible build، hashها و update channel را بررسی کنیم.
- حذف auto-update امنیت را به تنهایی تضمین نمی‌کند؛ update دستی امن و قابل تأیید لازم است.
- engine log، Zero Trust secrets، registration identity و private keys را از UI diagnostics و crash reports حذف کنیم.

## L×Box — معماری و مزیت‌های آن

مخزن: [Leadaxe/LxBox](https://github.com/Leadaxe/LxBox)  
مستندات: [Architecture](https://github.com/Leadaxe/LxBox/tree/main/docs)، [Protocols](https://github.com/Leadaxe/LxBox/blob/main/docs/PROTOCOLS.md)، [Kernel](https://github.com/Leadaxe/LxBox/blob/main/docs/KERNEL.md)  
مجوز اپ: GPL-3.0؛ core sing-box و fork آن نیز GPLv3-based است. ادغام/توزیع binary و source باید با تعهدات GPL و مجوز dependencyها تطبیق داده شود.

### Core

L×Box از sing-box-lx استفاده می‌کند، نه اینکه صرفاً JSON برای sing-box upstream بسازد. فورک شامل patch/extensionهایی مانند AmneziaWG 2.0، native XHTTP، PQ VLESS، DNS groups، round-robin balancing، idle suspend، MASQUE/CONNECT-IP outbound و crash/OOM reporting است. نسخه core به‌صورت pin نگهداری می‌شود و AAR از release fork دریافت و SHA256 بررسی می‌شود؛ این روش version drift را کم می‌کند ولی اعتماد به release artifact/maintainer را به وجود می‌آورد.

کنترل core از libbox CommandClient انجام می‌شود، نه Clash API با port باز. این الگو برای HyprDesk مطلوب است: **کنترل از IPC محلی محدود، بدون پنل HTTP ناخواسته یا port کنترل روی LAN.**

### WARP در L×Box

WARP/MASQUE یک outbound از sing-box-lx است و می‌تواند داخل config کنار سایر outboundها، route rule، detour، DNS، urltest/select، load balancing و chain قرار گیرد. L×Box علاوه بر WARP، import انواع subscription، URI، JSON، config file و node list را مدیریت می‌کند.

این نشان می‌دهد WARP نباید در HyprDesk به عنوان «یک VPN مستقل و جدا از routing» طراحی شود؛ بهتر است outbound/profile در graph موتور باشد و Global TUN یا local proxy با همان engine مدیریت شود.

### پروتکل‌ها و ادعاهای نسخه‌ای

README و PROTOCOLS مخزن قابلیت‌هایی چون VLESS/REALITY/XHTTP، ML-KEM-768، VMess، Trojan، Shadowsocks، Hysteria2، TUIC، Naïve، AnyTLS، SSH، SOCKS، WireGuard، AmneziaWG 1.x/2.0، MASQUE و Tailscale را فهرست می‌کنند. پشتیبانی هر پروتکل وابسته به fork/core version و build tags است؛ صرف وجود در README نباید به UI HyprDesk منتقل شود بدون test profile و engine validation.

### UI/Features که برای HyprDesk قابل اقتباس‌اند

- one-tap WARP، در کنار expert mode
- smart paste/import با format detection و preview
- subscriptions و profile cache با امکان disable بدون delete
- config graph، tag allocation و detour policy
- validation issues typed، dangling refs و selector/urltest errors
- per-app/domain/IP routing و DNS controls
- connection inspector و traffic counters
- latency/test speed و automatic selector
- internal JSON editor برای expert mode، با validation و diff قبل از apply
- log/diagnostics بدون port کنترل باز
- core version pin، hash verification، build stamp و crash reporting

## Aether vs L×Box

| معیار | Aether Android | L×Box |
|---|---|---|
| تمرکز | WARP در شبکه‌های دشوار | کلاینت چندپروتکلی |
| هسته | Aether engine + Android wrapper + HEV | sing-box-lx fork + libbox |
| Smart endpoint discovery | قابلیت محوری | بیشتر selector/urltest و node management |
| WARP | چند transport/tactic تخصصی | outbound MASQUE/WARP در config |
| Protocol breadth | WARP + modes/chains + custom Xray در Android | گسترده و core-centric |
| UI | Android Material You | Android app، import/profile workflows |
| مناسب Linux desktop | Engine/CLI باید جدا ارزیابی شود | Core می‌تواند با adapter/build مناسب بررسی شود؛ UI Android نه |
| license | AGPL-3.0-or-later و dependency notices | GPL-3.0 و core/dependency obligations |
| ریسک | engine/platform API و ادعاهای Smart/anti-DPI | fork maintenance، build/release artifact و license compliance |

## طراحی پیشنهادی WARP در HyprDesk

### 1. مفاهیم UI

صفحه Network → WARP:
- Connect / Disconnect و status واقعی
- Mode: Smart / MASQUE / WireGuard / Gool (فقط اگر engine پشتیبانی کند)
- Consumer / Zero Trust
- Active carrier: H3/QUIC یا H2/TCP
- Endpoint: Auto/Manual و scan range
- Last validated route و per-network profile
- RTT، loss، throughput، overhead، connection time
- proxy endpoint و TUN interface جدا و روشن
- diagnostics, export config (secret-free), reset profile

Expert settings در گروه‌های collapsible با info tooltip:
Protocol; Discovery/Scan; Endpoint; IP family; Noize; MASQUE H2/H3; TLS Fragmentation; ECH; MTU; keepalive; reconnect; DNS; split routing; kill switch; IPv6 policy; proxy sharing; Zero Trust; logs.

### 2. Linux engine strategy

**گزینه A (پیشنهاد پایه):** Sing-box adapter
- WARP/MASQUE outbound را با نسخه engine تست‌شده پیکربندی کند.
- profile/config schema versioned باشد.
- engine binary از distro/official source یا controlled build بیاید؛ pin/hash/signature verify.
- قابلیت‌های Aether-specific (Smart Auto scan, Noize, special Gool, ECH tactics) به عنوان capabilityهای مستقل فقط در صورت engine support واقعی فعال شوند.
- engine config قبل از اجرا validate شود و unsupported fields warning/error بدهد؛ حذف بی‌صدا ممنوع.

**گزینه B:** Aether engine adapter
- ابتدا بررسی شود engine Linux build و stable CLI/IPC/API دارد یا نه.
- SOCKS-only mode به عنوان Proxy mode؛ برای Global باید Linux TUN/route integration یا یک TUN adapter مجزا لازم است.
- Android wrapper/HEV code را بدون مطالعه license و Linux design منتقل نکنیم.
- Smart Auto scanner را از engine با interface قابل تست جدا کنیم.

**گزینه C:** Native WARP official client integration
- Cloudflare CLI/client به عنوان external backend برای registration/connection بررسی شود؛ UI status و protocol control از CLI نسخه‌محور باشد.
- مزیت پایداری رسمی؛ محدودیت در embedding، custom endpoint scan، DPI tactics و profile graph.
- نباید هم‌زمان با sing-box/Aether TUN مدیریت route را تصاحب کند.

### 3. Proxy vs Global

- **Proxy:** local SOCKS5/HTTP؛ فقط appهایی که proxy را تنظیم کرده‌اند. هیچ ادعای «کل سیستم» نشود.
- **Global:** فقط یک engine مالک TUN سیستم باشد؛ routing، DNS، IPv6، firewall، kill-switch، reconnect و crash recovery یک transaction واحد.
- WARP می‌تواند یک outbound داخل engine باشد؛ پروفایل‌های VLESS/Hysteria2 دیگر در همان engine route شوند، اما فقط یک inbound/TUN سراسری.
- اگر engine از WARP outbound پشتیبانی ندارد، UI باید بگوید unavailable؛ نباید با config fake یا tunnel مستقل دوم جبران شود.

### 4. DNS و leak protection

- DNS routeها باید از domain rules و active outbound پیروی کنند.
- Global mode بدون DNS tunnel/controlled resolver به «Connected» کامل نرسد.
- DNS direct fallback برای domainهای tunnel شده ممنوع یا explicit warning.
- IPv6 داخل تونل، explicit disable در interface مدیریت‌شده، یا fail-closed؛ فقط تنظیم داخل profile کافی نیست.
- leak test حداقل IPv4 egress، IPv6، resolver، UDP/TCP، route table و disconnect path را بسنجد.
- kill switch پیش از tunnel install و disconnect/crash fail-closed؛ exceptionها فقط endpoint bootstrap و loopback/LAN user-approved.
- NetworkManager و firewall موجود کاربر باید حفظ و transaction/rollback داشته باشند.

### 5. Share VPN

برای Linux، share over hotspot/Wi-Fi باید feature جدا باشد:
- انتخاب interface LAN و upstream tunnel
- HTTP/SOCKS5/PAC gateway و auth
- bind به LAN interface انتخابی، نه 0.0.0.0 به طور پیش‌فرض
- firewall rules، client list، bytes/active sessions، auto-stop
- تأیید کاربر قبل از بازکردن gateway
- hotspot management ممکن است نیازمند NetworkManager privileges و service helper باشد
- تست جلوگیری از LAN client leak به direct WAN

### 6. Smart Auto الگوریتم پیشنهادی

- candidate set محدود و قابل تنظیم، با rate limits و timeout.
- چند carrier/tactic را مرحله‌ای تست کند: baseline → H2/TCP در UDP-blocked → fragmentation/obfuscation/ECH فقط اگر مناسب و پشتیبانی‌شده.
- handshake + DNS + request واقعی داخل tunnel + route verification را شرط success قرار دهد.
- معیارها: connect time، RTT، packet loss، throughput، overhead، CPU، stability، DNS success.
- weighted score و per-network memory؛ کاربر می‌تواند manual lock کند.
- scan نباید ادعا کند DPI را «تشخیص قطعی» داده؛ فقط نتیجه probe و شکست/نشانه‌های محتمل را گزارش کند.
- گزینه aggressive با توضیح ترافیک/CPU/latency، confirmation و scan cap.
- diagnostics باید tactic sequence و reason code ثبت کند، نه credential یا private key.

## فازهای پیاده‌سازی

### W0 — audit و feasibility
- Aether Android source، engine CLI/API، Linux build، HEV dependency و licenses
- L×Box architecture/kernel/config builder/PROTOCOLS و fork delta
- Cloudflare consumer vs Zero Trust registration/identity
- Sing-box native MASQUE/WARP behavior، H2/H3 و current version
- license matrix و reproducible build policy

### W1 — core abstraction
- EngineAdapter, capabilities, health/status, start/stop/reload, validation, logs, config export
- WARP profile schema + encrypted secret storage + import/export
- version pinning، SHA256/signature check و engine crash/restart
- GPUI UI basic WARP page و real connection state

### W2 — Proxy mode
- WARP MASQUE/WireGuard profile و local SOCKS/HTTP
- app-specific proxy setup help
- endpoint scan و measured route selection، cancel/timeout/cache
- DNS health test و diagnostics

### W3 — System TUN / Global
- یک TUN owner
- helper privilege boundary، policy routing/nftables
- DNS, IPv6, kill switch, rollback, crash/disconnect handling
- transactionally switch Proxy ↔ Global
- test matrix در VM و Arch

### W4 — Expert anti-DPI features
- H2/TCP fallback، TLS fragmentation، ECH و Noize فقط با core support
- per-network Smart Auto، tactic scoring، manual endpoint
- clear capability matrix و unsupported states
- benchmark CPU/RAM/latency و privacy review

### W5 — Advanced routing/share
- domain/IP/CIDR/port/app/interface rules، priorities، Direct/Proxy/Block/DNS
- Zero Trust enrollment
- local proxy sharing / hotspot
- live connection monitor، traffic/DNS counters، JSON editor، profile backup

## معیار پذیرش

- هیچ قابلیت UI صرفاً تزئینی نباشد؛ هر setting از engine capability و validation مشتق شود.
- فقط یک system TUN فعال باشد؛ local proxies می‌توانند چندگانه باشند.
- Proxy و Global scope در UI و docs به وضوح مشخص باشد.
- هر connection state با health check واقعی، route/DNS checks پشتیبانی شود.
- kill switch و IPv6/DNS leak tests از disconnect، crash، suspend/resume و network switch عبور کنند.
- configs و logs secrets را پنهان کنند؛ file permissions امن.
- import/export round-trip و unknown fields حفظ یا به‌صراحت warning شوند.
- engine update pinned، hash-verified و rollbackable باشد.
- license notices/source offer و upstream modifications مطابق AGPL/GPL باشند.
- test روی VM و Arch/Hyprland واقعی؛ benchmark RAM/CPU و network behavior مستند.
- anti-DPI و endpoint discovery ادعاهای احتمالی/شبکه‌محور باشند، نه وعده bypass همیشگی.

## منابع اولیه

- [Aether Android repo](https://github.com/QW-AI-Code/Aether/)
- [Aether engine docs](https://github.com/QW-AI-Code/Aether/tree/main/native/aether/Docs)
- [Aether security audit 1.2.2](https://github.com/QW-AI-Code/Aether/blob/main/docs/SECURITY_AUDIT_1.2.2.md)
- [Aether security audit 1.2.3](https://github.com/QW-AI-Code/Aether/blob/main/docs/SECURITY_AUDIT_1.2.3.md)
- [Aether release history](https://github.com/QW-AI-Code/Aether/releases)
- [L×Box repo](https://github.com/Leadaxe/LxBox)
- [L×Box architecture/kernel docs](https://github.com/Leadaxe/LxBox/tree/main/docs)
- [L×Box protocol matrix](https://github.com/Leadaxe/LxBox/blob/main/docs/PROTOCOLS.md)
- [L×Box license](https://github.com/Leadaxe/LxBox/blob/main/LICENSE)
- [Cloudflare WARP modes](https://developers.cloudflare.com/warp-client/warp-modes/)
- [Cloudflare Linux WARP client](https://developers.cloudflare.com/warp-client/get-started/linux/)
- [Cloudflare One client architecture](https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/configure/route-traffic/client-architecture/)
- [Cloudflare coexistence with VPNs](https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/deployment/vpn/)
- [sing-box](https://github.com/SagerNet/sing-box)
