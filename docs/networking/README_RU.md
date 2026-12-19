# Исследование и проектирование расширенных сетевых функций HyprDesk

Дата: 19 декабря 2026. Это проектная спецификация, а не утверждение, что VPN-движок уже реализован. Ни один протокол не гарантирует обход цензуры.

## Протоколы
- Hysteria 2 работает поверх QUIC/UDP, использует TLS, аутентификацию и управление перегрузкой. Salamander маскирует пакеты с общим ключом; Gecko — экспериментальная фрагментация/padding handshake. Они не превращают заблокированный UDP в TCP. https://hy2.io/docs/developers/Protocol/ https://hy2.io/docs/advanced/Full-Client-Config/
- VLESS + REALITY требует совместимого движка и проверки UUID, endpoint, flow, SNI/server name, public key, short ID, fingerprint и transport. REALITY не является универсальным переключателем TLS. https://singbox.ai/wiki/configuration/shared/tls/index.html
- AmneziaWG зависит от версии: 1.5, 2.0 и 3.1 нельзя считать идентичными. Клиент и сервер должны быть совместимы; документация рекомендует переход на 3.1. https://docs.amnezia.org/documentation/amnezia-wg/ https://docs.amnezia.org/documentation/instructions/new-amneziawg-selfhosted/
- MASQUE включает CONNECT-UDP (RFC 9298), IP proxying (RFC 9484), HTTP/2 через TCP или HTTP/3 через QUIC. Поддержка зависит от клиента/сервера. https://www.rfc-editor.org/rfc/rfc9298.html https://datatracker.ietf.org/doc/html/rfc9484 https://www.iana.org/assignments/masque

## DPI
Фильтрация может блокировать IP/ASN, DNS, SNI/TLS fingerprints, протокольные сигнатуры и active probes, QUIC/UDP, анализировать размеры и время пакетов, сбрасывать соединения или незаметно терять трафик. Ситуация меняется по ISP и времени; нельзя обещать фиксированный «лучший протокол» для Ирана, России или Китая. OONI описывает TSPU и блокировки VPN-протоколов в России, отмечая ограничения измерений и временные эффекты. https://ooni.org/post/2024-russia-report/

## NekoBox+ WARP/MASQUE detour
Сообщество описывает: + → Manual Settings → MASQUE; отключить IPv6; включить HTTP/2 при необходимости TCP; задать SNI; временно выбрать работающий профиль в Profile detour для bootstrap; подключиться и проверить IP; затем установить detour=Direct и повторно проверить. https://4pda.to/forum/index.php?showtopic=1121122&st=2140
Это не нормативная конфигурация MASQUE и не гарантия:
- H2 работает по TCP, H3 по QUIC/UDP; H2 требует поддержки клиентом и сервером.
- detour может понадобиться для первоначального обнаружения/регистрации; прямую работу нужно проверить после отключения.
- SNI — имя TLS-хоста, а не магический обход; оно должно соответствовать серверу и клиенту.
- IPv6 off в профиле не означает системную защиту от утечек. Проверяйте DNS, маршруты, IPv6, UDP и reconnect.
- Cloudflare заявляет, что WARP не обеспечивает анонимность и не предназначен для имитации другой страны. https://developers.cloudflare.com/warp-client/warp-modes/

## AetherST
Документация описывает MASQUE H3/H2, WireGuard, Gool (nested WG), сканирование gateway, DNS/routing, upstream SOCKS/HTTP и HEV user-space SOCKS5 tunnel. https://immaghzbad.github.io/AetherST/ https://github.com/immaghzbad/AetherST
До аудита кода, лицензий, подписей релизов, зависимостей, приватности и платформ не считать его проверенной зависимостью. DPI resistance — заявление проекта, а не гарантия. SOCKS не равен системному TUN.

## Архитектура Linux
GPUI Kit → хранение/импорт профилей → версионированный engine adapter → монитор DNS/route → небольшой проверяемый privileged helper → TUN, policy routing, nftables и DNS. Лучше использовать зрелый движок (например sing-box), чем писать криптографию заново.

Proxy — локальный SOCKS5/HTTP и влияет только на proxy-aware приложения. Global/TUN направляет системный трафик через один выбранный движок и требует управления интерфейсом, маршрутами, DNS и firewall. Разрешить только один системный TUN; остальные профили могут работать только как локальные прокси.

Правила: домен, IP/CIDR, порт, протокол, приложение (если поддерживается), интерфейс и приоритет; действия Proxy, Direct, Block, DNS override. В Global запрещать прямой DNS fallback. IPv6 туннелировать, явно отключать на управляемых интерфейсах или блокировать fail-closed.

Kill switch включать до туннеля; при отключении/crash блокировать утечки, кроме выбранных loopback/LAN и строго ограниченного bootstrap endpoint. Изменения firewall/route/DNS требуют backup, validation, dry-run, audit log и rollback. Не перезаписывать настройки пользователя молча.

Кнопка Global должна показывать Proxy ON, Global ON, Connecting, Reconnecting, Fail-closed, DNS degraded, Leak test failed, Disconnected, а также профиль/движок/interface. Зелёный значок не доказывает отсутствие утечек.

## Приёмочные тесты
Сохранение протокольных полей при импорте/экспорте; native validation до системных изменений; один TUN; kill-switch при crash; проверка DNS; тест IPv4/IPv6/DNS/UDP/TCP/proxy chain/suspend/reconnect; честная индикация неподдерживаемых функций; полная документация на четырёх языках.

## Источники
Hysteria https://hy2.io/docs/developers/Protocol/ · REALITY https://singbox.ai/wiki/configuration/shared/tls/index.html · AmneziaWG https://docs.amnezia.org/documentation/amnezia-wg/ · MASQUE https://www.iana.org/assignments/masque · RFC 9298 https://www.rfc-editor.org/rfc/rfc9298.html · RFC 9484 https://datatracker.ietf.org/doc/html/rfc9484 · sing-box DNS https://singbox.ai/wiki/configuration/dns/index.html · TUN DNS https://sing-box.sagernet.org/configuration/inbound/tun/ · OONI https://ooni.org/post/2024-russia-report/ · WARP https://developers.cloudflare.com/warp-client/warp-modes/ · NekoBox+ https://4pda.to/forum/index.php?showtopic=1121122&st=2140 · AetherST https://immaghzbad.github.io/AetherST/
