# پژوهش و طراحی شبکه پیشرفته HyprDesk

تاریخ پژوهش: ۱۹ دسامبر ۲۰۲۶. این سند مشخصات طراحی است، نه ادعای پیاده‌سازی موتور VPN در نسخه فعلی. هیچ پروتکلی عبور قطعی از فیلترینگ را تضمین نمی‌کند.

## پروتکل‌ها
- Hysteria 2 بر QUIC/UDP، TLS، احراز هویت و کنترل ازدحام متکی است. Salamander بسته‌ها را با کلید مشترک مبهم می‌کند؛ Gecko خردسازی و padding آزمایشی دست‌دهی است. هیچ‌کدام UDP مسدود را به TCP تبدیل نمی‌کنند. https://hy2.io/docs/developers/Protocol/ و https://hy2.io/docs/advanced/Full-Client-Config/
- VLESS + REALITY باید از موتور سازگار استفاده کند و UUID، مقصد، flow، SNI/server name، public key، short ID، fingerprint و transport را اعتبارسنجی کند. REALITY گزینه عمومی TLS نیست. https://singbox.ai/wiki/configuration/shared/tls/index.html
- AmneziaWG نسخه‌محور است؛ 1.5، 2.0 و 3.1 را یکسان فرض نکنید. پارامترها و نسخه کلاینت/سرور باید سازگار باشند. مستندات Amnezia مهاجرت به 3.1 را توصیه می‌کند. https://docs.amnezia.org/documentation/amnezia-wg/ https://docs.amnezia.org/documentation/instructions/new-amneziawg-selfhosted/
- MASQUE یک خانواده است: CONNECT-UDP (RFC 9298)، تونل IP (RFC 9484)، HTTP/2 روی TCP یا HTTP/3 روی QUIC. پشتیبانی به کلاینت، سرور و احراز هویت بستگی دارد. https://www.rfc-editor.org/rfc/rfc9298.html https://datatracker.ietf.org/doc/html/rfc9484 https://www.iana.org/assignments/masque

## مدل DPI
روش‌ها شامل مسدودسازی IP/ASN، DNS، SNI و fingerprint TLS، امضای پروتکل و probing فعال، قطع QUIC/UDP، تحلیل طول/زمان بسته‌ها، reset، محدودسازی سرعت و افت خاموش هستند. شرایط ISP و زمان تغییر می‌کند؛ ادعای «بهترین پروتکل ثابت برای ایران/روسیه/چین» قابل اتکا نیست. OONI درباره TSPU و اختلال پروتکل‌های VPN در روسیه گزارش داده و محدودیت اندازه‌گیری و اثرهای موقت را هم ذکر کرده است. https://ooni.org/post/2024-russia-report/

## روش NekoBox+ برای WARP/MASQUE
راهنمای جامعه: + → Manual Settings → MASQUE؛ IPv6 خاموش؛ در صورت نیاز به TCP، HTTP/2 روشن؛ SNI تنظیم؛ برای bootstrap اولیه یک پروفایل سالم را موقتاً در Profile detour انتخاب؛ اتصال و بررسی؛ سپس detour را به Direct تغییر داده و دوباره آزمایش کنید. منبع: https://4pda.to/forum/index.php?showtopic=1121122&st=2140
این دستورالعمل رسمی استاندارد MASQUE نیست:
- H2 روی TCP است و H3 روی QUIC/UDP؛ H2 فقط با پشتیبانی کلاینت و سرور کار می‌کند.
- detour ممکن است برای کشف یا ثبت اولیه لازم باشد؛ اتصال مستقل پس از Direct باید تست شود.
- SNI نام میزبان TLS است، نه پارامتر جادویی عبور؛ باید با سرور و پیاده‌سازی سازگار باشد.
- خاموش کردن IPv6 در یک پروفایل، محافظت سراسری نیست. DNS، route، IPv6، UDP و reconnect را تست کنید، نه فقط IP نمایش‌داده‌شده.
- Cloudflare می‌گوید WARP ناشناس‌سازی نیست و برای نمایش موقعیت کشوری دیگر طراحی نشده است. https://developers.cloudflare.com/warp-client/warp-modes/

## AetherST
مستندات پروژه MASQUE H3/H2، WireGuard، Gool (WG تو در تو)، اسکن gateway، DNS و routing، پراکسی بالادستی SOCKS/HTTP و تونل SOCKS5 فضای کاربر HEV را معرفی می‌کند. https://immaghzbad.github.io/AetherST/ https://github.com/immaghzbad/AetherST
تا بررسی سورس، مجوز، امضای انتشار، وابستگی‌ها، حریم خصوصی و پشتیبانی پلتفرم، آن را وابستگی تأییدشده ندانید. ضد DPI بودن تضمین عمومی نیست. SOCKS به تنهایی تانل کل سیستم نیست؛ TUN یا route/firewall دارای دسترسی لازم است.

## معماری پیشنهادی
GPUI Kit → ذخیره/واردکردن پروفایل → آداپتور موتور نسخه‌دار → پایش اتصال/DNS/route → helper کوچک قابل ممیزی → TUN، policy routing، nftables و DNS لینوکس. موتور معتبر مانند sing-box بهتر از بازنویسی رمزنگاری و پروتکل است.

Proxy پراکسی محلی SOCKS5/HTTP است و فقط برنامه‌های سازگار را پوشش می‌دهد. Global/TUN ترافیک سیستم را از یک موتور منتخب عبور می‌دهد و به مدیریت interface، route، DNS و firewall نیاز دارد. فقط یک TUN سراسری فعال مجاز باشد؛ پروفایل‌های دیگر صرفاً پراکسی محلی.

قواعد باید دامنه، IP/CIDR، پورت، پروتکل، برنامه (در صورت پشتیبانی)، interface و اولویت را تطبیق دهند؛ عمل‌ها Proxy، Direct، Block و DNS اختصاصی. در حالت Global از DNS مستقیم fallback جلوگیری شود. IPv6 باید داخل تانل باشد، صریحاً روی رابط مدیریت‌شده خاموش یا fail-closed مسدود شود.

Kill switch پیش از شروع تانل فعال شود و در قطع/crash ترافیک را ببندد؛ فقط loopback/LAN انتخاب‌شده و bootstrap بسیار محدود endpoint مجاز باشد. قبل از تغییر firewall/route/DNS بکاپ، اعتبارسنجی، dry-run، ثبت و rollback لازم است. تنظیمات کاربر نباید بی‌صدا بازنویسی شوند.

حالت دکمه Global باید واقعی باشد: Proxy ON، Global ON، Connecting، Reconnecting، Fail-closed، DNS degraded، Leak test failed، Disconnected. پروفایل/موتور/interface نمایش داده شود؛ سبز بودن آیکون اثبات عدم نشت نیست.

## تست پذیرش
حفظ فیلدها در import/export؛ اعتبارسنجی موتور پیش از تغییر سیستم؛ فقط یک TUN؛ تست kill-switch در قطع/crash؛ تأیید resolver DNS؛ تست IPv4/IPv6/DNS/UDP/TCP/proxy chain/suspend/reconnect؛ گزارش صادقانه قابلیت‌های پشتیبانی‌نشده؛ راهنمای چهارزبانه نصب، پروفایل، routing، DNS، تست نشت و عیب‌یابی.

## منابع
Hysteria https://hy2.io/docs/developers/Protocol/ · REALITY https://singbox.ai/wiki/configuration/shared/tls/index.html · AmneziaWG https://docs.amnezia.org/documentation/amnezia-wg/ · MASQUE https://www.iana.org/assignments/masque · RFC 9298 https://www.rfc-editor.org/rfc/rfc9298.html · RFC 9484 https://datatracker.ietf.org/doc/html/rfc9484 · DNS sing-box https://singbox.ai/wiki/configuration/dns/index.html · TUN DNS https://sing-box.sagernet.org/configuration/inbound/tun/ · OONI https://ooni.org/post/2024-russia-report/ · WARP https://developers.cloudflare.com/warp-client/warp-modes/ · NekoBox+ https://4pda.to/forum/index.php?showtopic=1121122&st=2140 · AetherST https://immaghzbad.github.io/AetherST/
