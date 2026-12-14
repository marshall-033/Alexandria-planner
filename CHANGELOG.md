# Changelog

## 0.4.1 - 2026-12-14

### English

- **Logo on load**: the lighthouse and the name for about two seconds when the page opens, then a soft fade into the page
  (only on a full page load, not when moving inside the planner; a click or any key skips it; off with reduced motion).
- **The lighthouse leads home**: clicking the logo in the sidebar opens the sticker board from any page.
- **Clear notifications**: a "Clear" button in the notifications list empties your own feed (stickers and other people's
  notifications stay).
- Fixed: with the sidebar folded to icons the notifications list was cut off at the sidebar's edge, and a click on its
  right part landed on the board underneath.
- Fixed: with the sidebar folded the highlight of the current page stuck out past the sidebar and did not follow it while
  folding; the search button lost its icon.

### Русский

- **Логотип при загрузке**: маяк и название примерно на две секунды при открытии страницы, затем мягкий переход в страницу
  (только при полной загрузке, не при переходах внутри планера; клик или любая клавиша пропускают; выключено при
  «уменьшении движения» в системе).
- **Маяк ведёт домой**: клик по логотипу в боковой панели открывает доску со стикерами с любой страницы.
- **Очистка уведомлений**: кнопка «Очистить» в списке уведомлений удаляет ваши уведомления (стикеры и уведомления
  других людей остаются).
- Исправлено: при свёрнутой до иконок боковой панели список уведомлений обрезался по её краю, а клик по правой части
  попадал в доску под ним.
- Исправлено: при свёрнутой боковой панели подсветка текущего раздела вылезала за её край и не сжималась вместе с ней;
  у кнопки поиска пропадала иконка.

## 0.4.0 - 2026-12-14

### English

- **Regions**: the first-run wizard starts in English and asks for the region (27 of them), then the language, then the mode.
  The region puts its languages and time zones first, sets the public holiday calendar and date formats
  (12-hour clock and Sunday-first week in the USA and Canada). Changeable in Administration → Mode and region.
- **17 languages**: Ukrainian, Polish, Spanish, Portuguese, French, Italian, Turkish, Chinese, Japanese and Korean joined
  English, Russian, German, Czech, Belarusian, Kazakh and Georgian: the interface, Telegram messages, the Excel report
  and the example company. Telegram users who are not linked yet get their own language or the region's.
- **First launch**: a short intro film about the lighthouse (skippable), dropdowns for region and language, animated steps,
  and "Start with an example" to fill a new install with fictional colleagues and stickers.
- **Public holidays** by country and state: a warning for a deadline on a holiday; "working days" repeats skip holidays.
- **Company directory sign-in** (Active Directory / LDAP) with presets, a test login, accounts created on first sign-in
  and disabled AD accounts switched off.
- **Stickers from other systems**: a secret address per system (JSON, form or plain text, 30 requests a minute),
  renewable at any time; **stickers from mail** over IMAP with attachments.
- **Delegate reminders** and a "Waiting on others" counter; **weekly review** of stale stickers with the week in numbers.
- **Ctrl+K** search across stickers, pages and commands.
- **Import** from Trello, Todoist and CSV tables (column names understood in all 17 languages, day-first dates outside North America).
- **Backup and restore** of everything in one .zip from the admin panel; works across SQLite and PostgreSQL.
- **Share → Planner** on Android phones.
- **Optional AI helper** (Ollama, LM Studio, any OpenAI-compatible API): quadrant and deadline hint, discussion summary.
- **Public demo mode** (`PLANNER_DEMO=true`) and a one-command installer (`install.sh`).
- The WireGuard fallback for Telegram is shown only in the Russia, Belarus and CIS regions.
- Security: a mail letter is attributed to a colleague only when the mail server confirms the sender (DKIM / DMARC);
  the shared demo account cannot be locked, renamed or removed; directory sign-in never shadows a local login that differs
  only in case; AI requests are limited to 10 a minute per person; imports to 2000 tasks per file; the installer creates `.env`
  readable only by its owner; i18next updated (GHSA-6jcc-5g8w-32mx).
- Fixed: restoring a backup on PostgreSQL.

### Русский

- **Регионы**: мастер первого запуска начинается на английском и спрашивает регион (их 27), потом язык, потом режим.
  Регион ставит свои языки и часовые пояса первыми, задаёт календарь праздников и форматы дат
  (12-часовое время и неделя с воскресенья в США и Канаде). Меняется в «Администрирование → Режим и регион».
- **17 языков**: к русскому, английскому, немецкому, чешскому, белорусскому, казахскому и грузинскому добавились украинский,
  польский, испанский, португальский, французский, итальянский, турецкий, китайский, японский и корейский: интерфейс,
  сообщения Telegram, отчёт Excel и пример компании. Ещё не привязанные пользователи Telegram получают ответ на своём
  языке или на языке региона.
- **Первый запуск**: короткий фильм про маяк (можно пропустить), выпадающие списки региона и языка, анимация шагов
  и «Начать с примера» — новая установка заполняется вымышленными коллегами и стикерами.
- **Праздники** по стране и региону: предупреждение о сроке в праздник; повторы «по рабочим дням» праздники пропускают.
- **Вход через каталог компании** (Active Directory / LDAP): готовые шаблоны, проверка на логине, учётные записи создаются
  при первом входе, отключённые в AD выключаются.
- **Стикеры из других систем**: секретный адрес для каждой системы (JSON, форма или простой текст, 30 запросов в минуту),
  его можно сменить в любой момент; **стикеры из почты** по IMAP вместе с вложениями.
- **Напоминания исполнителям** и счётчик «Жду ответа»; **разбор недели** с застоявшимися стикерами и неделей в цифрах.
- Поиск **Ctrl+K** по стикерам, разделам и командам.
- **Перенос** из Trello, Todoist и CSV-таблиц (названия столбцов понимаются на всех 17 языках, даты день/месяц везде, кроме США и Канады).
- **Резервная копия и восстановление** всего в одном .zip из админки; работает между SQLite и PostgreSQL.
- **«Поделиться → Планер»** на телефонах Android.
- **ИИ-помощник по желанию** (Ollama, LM Studio, любой OpenAI-совместимый API): подсказка квадранта и срока, пересказ обсуждения.
- **Публичное демо** (`PLANNER_DEMO=true`) и установка одной командой (`install.sh`).
- Резервная связь с Telegram через WireGuard показывается только в регионах Россия, Беларусь и СНГ.
- Безопасность: письмо засчитывается сотруднику, только если почтовый сервер подтвердил отправителя (DKIM / DMARC);
  общий демо-аккаунт нельзя заблокировать, переименовать или удалить; вход через каталог не подменяет местный логин,
  отличающийся только регистром; запросы к ИИ ограничены 10 в минуту на человека, перенос — 2000 задач за файл;
  установщик создаёт `.env`, доступный только владельцу; обновлён i18next (GHSA-6jcc-5g8w-32mx).
- Исправлено: восстановление резервной копии на PostgreSQL.

## 0.3.0 - 2026-11-24

### English

- New optional theme **Coral** (Profile → Appearance): dark glass cards, coral gradients and soft glow.
  Each user picks it for themselves; the default theme does not change.
- New optional theme **Emerald**: deep green and gold over a real photo of the Caucasus that changes every day
  (seven photos, new one at 5:00 local time, smooth cross-fade). The photo caption sits on the background, under the panels;
  the greeting is solid ivory so it reads over any photo.
- Sidebar setting in Profile → Appearance: Full, Icons only, or Slides out (hides at the left edge, slides out on hover;
  a red dot on the edge means new notifications). The round button on its edge still collapses it to icons. Remembered on each device.
- **Checklists** inside a sticker: steps with ticks, progress on the small sticker («2/5»); the author and the people handling it can tick.
- **Repeating stickers**: every day, Monday to Friday, chosen weekdays, monthly (31 → the month's last day), every N days/weeks/months.
  A missed run creates one sticker, not a pile; while the previous one is open no duplicate appears; the series stops itself
  with a reason if its recipient leaves. Managed in Profile → Repeating stickers.
- **Templates**: save the new-sticker form as a personal template and fill it in one click; same name replaces.
- **Deadline in words**: «завтра», «к пятнице», «через 2 недели», «5 декабря», «tomorrow», «on Dec 5» in the title become the deadline
  (shown as a chip that can be dismissed). Russian and English.
- **Keyboard**: N — new sticker, / — search, F — focus (also on the Russian layout).
- **Focus mode**: only Urgent and important plus a 25/5 minute timer that survives reloads and closed tabs.
- **Clean days**: how many working days in a row the inbox was sorted and nothing was overdue; days off do not break it.
- The «User guide» link in Profile opened the app instead of the guide; folders with an index page are now served.
- Phone layout: the inbox hint no longer squeezes into a narrow column.
- **Profile photo**: click the circle with your initials in Profile, pick a picture, move and zoom it in the circle.
  It is cropped and shrunk in the browser (256×256), stored in the database (so backups hold it) and shown to signed-in colleagues
  on stickers, lists and notifications. «Remove photo» brings the initials back.
- Icons-only sidebar opens over the page while the mouse rests on it and folds when it leaves; a quick pass does not open it,
  a click on a link closes it. Both folded modes open from the keyboard too.
- Every page except the board sits in one centred column of the same width; admin tabs without a card got one.
- Emerald: the photo is a little darker and calmer, so details stay visible but do not pull the eye.
- Switching pages no longer shifts the picture when a scroll bar appears (the scroll bar's place is always kept).
- User guide: screenshots were stretched on narrow screens; they keep their proportions now.
- Name and logo terms: the code stays MIT, the name and logo belong to the author (TRADEMARKS.md).

### Русский

- Новая тема оформления **«Коралл»** (Профиль → Внешний вид): тёмные «стеклянные» карточки, коралловые градиенты и мягкая подсветка.
  Каждый выбирает её сам для себя, тема по умолчанию не меняется.
- Новая тема **«Изумруд»**: тёмно-зелёный с золотом поверх настоящей фотографии Кавказа, которая меняется каждый день
  (семь фото, новое — в 5:00 по местному времени, с плавным переходом). Подпись к фото лежит на фоне, под рабочими блоками;
  приветствие — светлое и читается поверх любого фото.
- Боковое меню настраивается в «Профиль → Внешний вид»: «Полное», «Только иконки» или «Выезжает» (прячется у левого края и выезжает
  при наведении; красная точка на краю — новые уведомления). Круглая кнопка на краю по-прежнему сворачивает его до иконок. Запоминается на каждом устройстве.
- **Чек-листы** внутри стикера: пункты с галочками, на маленьком стикере виден прогресс «2/5»; отмечать могут автор и те, кто ведёт стикер.
- **Повторяющиеся стикеры**: каждый день, по будням, по выбранным дням недели, раз в месяц (31-е → последний день месяца), раз в N дней/недель/месяцев.
  Пропущенный запуск даёт один стикер, а не пачку; пока прошлый открыт, дубль не появляется; если получатель уволен, повтор
  останавливается сам и показывает причину. Управление — Профиль → Повторяющиеся стикеры.
- **Шаблоны**: форму нового стикера можно сохранить как личный шаблон и заполнять в один клик; то же имя — замена.
- **Срок словами**: «завтра», «к пятнице», «через 2 недели», «5 декабря», «tomorrow», «on Dec 5» в заголовке становятся сроком
  (видно плашкой, её можно отклонить). Русский и английский.
- **Клавиши**: N — новый стикер, / — поиск, F — фокус (работает и в русской раскладке).
- **Режим «Фокус»**: только «Срочно и важно» и таймер 25/5 минут, который переживает перезагрузку и закрытую вкладку.
- **Дни без хвостов**: сколько рабочих дней подряд входящие разобраны и нет просроченного; выходные серию не рвут.
- Ссылка «Руководство» в профиле открывала приложение вместо руководства — исправлено.
- На телефоне подсказка у входящих больше не сжимается в узкую колонку.
- **Фото профиля**: нажмите на кружок с инициалами в профиле, выберите снимок, подвиньте и увеличьте его в круге.
  Фото обрезается и уменьшается прямо в браузере (256×256), хранится в базе (попадает в резервные копии) и видно коллегам
  на стикерах, в списках и уведомлениях. «Убрать фото» возвращает инициалы.
- Меню «Только иконки» раскрывается поверх страницы, пока на нём мышь, и сворачивается, когда её уводишь; от случайного пролёта мыши
  не открывается, по клику на пункт закрывается. Оба свёрнутых режима открываются и с клавиатуры.
- Все страницы, кроме доски, стоят в одной колонке одинаковой ширины по центру; вкладки администрирования без карточки получили её.
- «Изумруд»: фото немного приглушено, рельеф и детали видны, но не отвлекают.
- При переходе между страницами картинка больше не дёргается из-за появления полосы прокрутки (место под неё всегда оставлено).
- Руководство: на узких экранах скриншоты растягивались, теперь сохраняют пропорции.
- Название и логотип: код по-прежнему под MIT, название и логотип принадлежат автору (TRADEMARKS.md).

## 0.2.1 - 2026-11-08

### English

- Includes all `0.2.0-beta.1` changes:
  - literal quadrant names and refreshed user guide;
  - beta rollout on Synology;
  - team mode and personal diary mode;
  - inbox triage mode;
  - personal calendar feed (ICS);
  - time off with a deputy.
- Admin update notices and manual update checks in **Administration → Updates**.
- One-click in-app updates through an optional `updater` sidecar service:
  - app and updater communicate only via shared files;
  - updater health heartbeat and request/status tracking in admin UI;
  - apply stable/beta updates directly from the admin card with live progress.

### Русский

- Включает все изменения `0.2.0-beta.1`:
  - буквальные названия квадрантов и обновлённое руководство пользователя;
  - раскатка beta на Synology;
  - командный режим и режим личного ежедневника;
  - режим разбора входящих по одному;
  - личный календарный фид (ICS);
  - отпуск и замещение.
- Уведомления администраторам о новых релизах и ручная проверка обновлений в **Администрирование → Обновления**.
- Обновление в один клик через опциональный sidecar-сервис `updater`:
  - приложение и updater общаются только через файлы в общем каталоге;
  - heartbeat updater-сервиса и отображение статуса запроса в админке;
  - запуск обновления stable/beta прямо из карточки администратора с отображением прогресса.
