# RelayVault 0.4.0 для Windows x64

[Установка и примеры](../README.ru.md) · [Исходный код установщика](../src/install.rs)

При обновлении с 0.3 закройте клиенты и запустите установщик. Проверьте новые команды в Codex через `/hooks`. Старые подтверждения могут не действовать после смены пути. Данные остаются в `~/.relayvault/memory.sqlite3`. Предыдущие конфигурации сохраняются рядом с новыми в файлах `*.bak`.

## Облако

Поиск работает без ключа. Для платных сводок через Command Code в PowerShell 7 выполните команды ниже. Ключ вводится в скрытом приглашении и сохраняется через Windows DPAPI для текущего пользователя.

~~~powershell
New-Item -ItemType Directory -Force ~/.relayvault | Out-Null
Read-Host -AsSecureString | ConvertFrom-SecureString | Set-Content ~/.relayvault/commandcode.dpapi -Encoding ascii
~~~

После настройки перезапустите фоновый процесс. Автоматически собранные сообщения могут получить разрешение на отправку. Перед включением проверьте старые записи и очередь. Ручные записи по умолчанию закрыты для Savant. Переменная окружения `RELAY_SUBQ=0` у клиентов и фонового процесса отключает облачные запросы. Пауза на панели приостанавливает автоматическую обработку. Ручные команды MCP остаются доступны.

## Сборка

Нужны стабильный Rust с поддержкой редакции 2024 и инструменты MSVC. Для упаковки распакуйте Windows x64 wheel onnxruntime 1.32.0 и задайте путь к каталогу с `capi/onnxruntime.dll`, `LICENSE` и `ThirdPartyNotices.txt`.

~~~powershell
cargo test --release --locked
cargo build --release --locked
$env:ORT_ROOT = 'C:\build\onnxruntime'
.\packaging\build.ps1
~~~

## Удаление

Закройте клиенты, остановите процессы RelayVault и удалите ярлыки RelayVault из меню «Пуск» и автозагрузки. Уберите записи relayvault из конфигураций MCP и hooks.json в Codex и Antigravity, удалите каталог `~/.config/opencode/plugins/relayvault` и регистрацию MCP в OpenCode. После проверки путей можно удалить программу из `%LOCALAPPDATA%\Programs\RelayVault`. База, ключ и модель в `~/.relayvault` сохраняются отдельно.
