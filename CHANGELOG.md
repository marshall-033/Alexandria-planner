# Changelog

## Unreleased

### English

- New optional theme **Coral** (Profile → Appearance): dark glass cards, coral gradients and soft glow.
  Each user picks it for themselves; the default theme does not change.
- New optional theme **Emerald**: deep green and gold over a real photo of the Caucasus that changes every day
  (seven photos, new one at 5:00 local time, smooth cross-fade). Photo credits are shown in the corner.
- The sidebar can be collapsed to icons with the round button on its edge; the choice is remembered on each device.
- Phone layout: the inbox hint no longer squeezes into a narrow column.

### Русский

- Новая тема оформления **«Коралл»** (Профиль → Внешний вид): тёмные «стеклянные» карточки, коралловые градиенты и мягкая подсветка.
  Каждый выбирает её сам для себя, тема по умолчанию не меняется.
- Новая тема **«Изумруд»**: тёмно-зелёный с золотом поверх настоящей фотографии Кавказа, которая меняется каждый день
  (семь фото, новое — в 5:00 по местному времени, с плавным переходом). Автор фото указан в углу экрана.
- Боковое меню можно свернуть до иконок круглой кнопкой на его краю; выбор запоминается на каждом устройстве.
- На телефоне подсказка у входящих больше не сжимается в узкую колонку.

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
