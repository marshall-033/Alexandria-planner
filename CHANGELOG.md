# Changelog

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
