# Публикация ЛР4 в отдельном репозитории GitHub

Этот каталог НЕ связан с предыдущим проектом `supwir/SportStat`. Название нового приватного репозитория: `supwir/SportStat-Lab4`.

1. Распакуйте архив `SportStat-Lab4_отдельный_репозиторий.zip` на рабочий стол. Должна появиться папка `SportStat-Lab4`.
2. Откройте PowerShell в папке `SportStat-Lab4`.
3. Если нет GitHub CLI: `winget install --id GitHub.cli -e` и переоткройте PowerShell.
4. Выполните `gh auth login --hostname github.com --web` (войти как `supwir`).
5. Проверка: `gh api user --jq '.login'` должна вывести `supwir`.
6. Запустите `powershell -NoProfile -ExecutionPolicy Bypass -File .\01_create_repository.ps1`.
7. Перейдите на `https://github.com/supwir/SportStat-Lab4`.

Если `supwir/SportStat-Lab4` уже существует, скрипт использует его и отправляет первоначальный коммит. Не создавайте другой `origin` внутри этой папки.

Опциональная автосинхронизация: `powershell -NoProfile -ExecutionPolicy Bypass -File .\02_auto_commit.ps1`. Отслеживание останавливается после закрытия PowerShell.

**Безопасность:** файл `.env` не публикуется. Секреты и реальные персональные данные не должны находиться в Git.

Для локального запуска этого отдельного экземпляра: `Copy-Item .env.example .env`, задайте секреты, затем `docker compose up --build -d`. ВНИМАНИЕ: предыдущий проект уже использует порты 5173/8000/5433, поэтому запускать оба проекта одновременно без изменения портов нельзя.
