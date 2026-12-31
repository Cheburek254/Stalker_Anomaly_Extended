# Дополнения к «Живой Зоне»

Начинаем с Anomaly 1.5.3, MT 2026.12.26 и «Живой Зоны». После контрольной новой игры подключаем по одному пакету. Порядок ниже выбран для проверки проекта. Столбец «После» задаёт порядок прогона и не заменяет требования автора. Внешние архивы не включены в наш ZIP. Совместимость с игровым клиентом ещё не проверена.

Номера взяты из [списка GAMMA](https://github.com/Grokitach/Stalker_GAMMA/blob/main/G.A.M.M.A/modpack_data/modlist.txt). Имена важнее номеров, порядок меняется между обновлениями. По возможности используем исходный пакет автора, сохраняем его версию и отдельную папку MO2. Упоминание в сборке не подтверждает совместимость с нашей версией.

## Первый профиль анимаций

| Пакет и источник | GAMMA | После | Что проверить |
|---|---|---|---|
| [Mod Configuration Menu](https://github.com/RAX-Anomaly/Anomaly-Mod-Configuration-Menu) | 109 | MT | Настройки расширений. Установить первым в профиле анимаций. Проверить главное меню и сохранение настроек. Сама «Живая Зона» работает без MCM. |
| [Food, Drug and Drinks Animations 0.9](https://www.moddb.com/mods/stalker-anomaly/addons/food-drug-and-drinks-animations-reuploaded/) | 40 | Mod Configuration Menu | Основа еды, питья, медицины и разделки. Передать анимации внешней сборке в КПК. Первые проверки провести без открытия рюкзака и подбора предметов с анимацией. |
| [FDDA Enhanced Animations — Food and Drinks](https://github.com/Mirrowel/FDDA-enhanced-animations-Food-n-Drinks/releases) | 371 | Food, Drug and Drinks Animations 0.9 | Принимать только наборы для используемых предметов. Проверить еду, питьё, многозарядные предметы, дозу и момент расхода. Брать пакет Releases. |
| [Better Bolt Animations](https://github.com/Grokitach/Stalker_GAMMA/blob/main/G.A.M.M.A/modpack_data/modlist.txt#L683) | 98 | MT | Маленький самостоятельный тест броска. Сравнить короткий и сильный бросок с бонусами навыка. Не соединять с другой заменой болта. |
| [Yet Another Knife Reanimation](https://www.moddb.com/mods/stalker-anomaly/addons/yet-another-knife-reanimation-v22) | см. список | MT | Подключить единым пакетом со скриптом uni_anim_knife. Проверить выбор ножа, удар, возврат к оружию и разделку. |
| [AK Family Reanimation](https://www.moddb.com/mods/stalker-anomaly/addons/ak-reanimation-moddb-release) | 421 | MT | Первый оружейный пакет поверх MT. Сверить секции HUD, кости, звуки, положение прицела и замену крышки. Оставить собственную баллистику и типы патронов. |

## Вторая очередь и отдельные варианты

| Пакет и источник | GAMMA | После | Что проверить |
|---|---|---|---|
| [The Hands/Arms Project — Rework](https://www.moddb.com/addons/thap-rework) | 375 отключён | MT | Отдельная проверка рук для пакета медицинских анимаций. Подобрать вариант для костюмов, проверить кисти и перчатки. В списке GAMMA слой помечен минусом. |
| [FDDA Enhanced Animations — Medical / EXO](https://www.moddb.com/mods/stalker-anomaly/addons/fdda-enhanced-animations-medical-exo-anims) | 378 | Food, Drug and Drinks Animations 0.9, The Hands/Arms Project — Rework | В отдельной копии профиля сверить вариант рук и исправления автора под выбранную версию. Без замены логики здоровья проверить бинт, стимулятор, армейскую аптечку и экзоскелет. |
| [FDDA Redone](https://www.moddb.com/mods/stalker-anomaly/addons/fdda-redone) | 447 | Food, Drug and Drinks Animations 0.9 | Сравнить с базовым FDDA в отдельном профиле. Установить поверх оригинала по инструкции автора. Старый FDDA Redone Fixes №456 пропустить. Повторно проверить рюкзак и быстрый сброс. |
| [G.A.M.M.A. 3D PDA and Headlamp Animations](https://github.com/Grokitach/Stalker_GAMMA/blob/main/G.A.M.M.A/modpack_data/modlist.txt#L287) | см. список | MT | Изучить зависимости от HUD и скриптов сборки. Проверить смену вкладок во время включения КПК и состояние фонаря. Не заменять регистрацию вкладок MT. |
| [Better Upgrade Tooltips](https://github.com/Grokitach/Stalker_GAMMA/blob/main/G.A.M.M.A/modpack_data/modlist.txt#L370) | 497 | MT | Сравнить с нашей оружейной. Сохранить сведения о совместимости деталей и размерах предметов. Проверить русские строки и масштаб. |
| [AS VAL Reanimation](https://github.com/Grokitach/Stalker_GAMMA/blob/main/G.A.M.M.A/modpack_data/modlist.txt#L448) | 366 | MT | Проверить прицелы, глушитель и 9×39 после успешной проверки АК. Секции боеприпасов остаются нашими. |
| [Mossberg 590 Reanimation](https://github.com/Grokitach/Stalker_GAMMA/blob/main/G.A.M.M.A/modpack_data/modlist.txt#L301) | 423 | MT | Проверить поштучное заряжание, смену типа снаряда, обрыв перезарядки и остаток дроби. |

## Только для новой игры с расширенной картой

| Пакет и источник | GAMMA | После | Что проверить |
|---|---|---|---|
| [New levels 0.53](https://www.moddb.com/mods/stalker-anomaly/addons/promzone-level) | внешний | MT | Отдельная новая игра. Промзона, Grimwood, Южный и две подземные карты. До интеграции сверить спавн, переходы, ID карт, цены, связь, посты и сохранения. |

## Исключить из текущей сборки

| Пакет и источник | GAMMA | После | Что проверить |
|---|---|---|---|
| [Procedural Movement Animations](https://www.moddb.com/mods/stalker-anomaly/addons/procedural-movement-animations) | 462 | MT | Свежая правка требует Modded Exes от 31.12.2026. Срез MT от 26.12.2026 сохраняем. Пересмотреть после отдельного теста нового движка. |
| [Anomaly Magazines Redux](https://github.com/Grokitach/Stalker_GAMMA/blob/main/G.A.M.M.A/modpack_data/modlist.txt#L26) | отключён | MT | Механика магазинов исключена по решению проекта. Не подключать промежуточные патчи под неё. |
| [BHS и комплексная медицина GAMMA](https://github.com/Grokitach/Stalker_GAMMA/blob/main/Patchnotes.md) | внешний | MT | Уже есть свои травмы и болезни. Дублирование отслеживания конечностей и расхода препаратов требует адаптера. |
| [Экономика, A-Life, инвентарь и сохранения GAMMA](https://github.com/Grokitach/Stalker_GAMMA/blob/main/G.A.M.M.A/modpack_data/modlist.txt) | внешний | MT | Сохраняем собственные цены, валюты, сетку, A-Life и новую игру. Не переносить старые bin, папку overwrite или профили целиком. |

## Контроль конфликтов

Сравнить пакеты до установки через `python tools/addons35.py --scan путь_к_пакету ...`. Поддерживаются ZIP и распакованные папки. В отчёт попадают замены скриптов, игровых конфигов, карт, файлов MT и совпадения между пакетами. Файлы из пакетов не запускаются. Скриптовые перехваты под другими именами и конфликты секций DLTX при этом могут остаться незамеченными.

В «Персонаж → Дополнения» передать таймеры анимаций внешней сборке при проверке FDDA. В профиле «LZ Animations» оставить только один набор рук и один вариант каждого действия. После каждого слоя проверить отмену, расход одного заряда и повтор после загрузки. На полный прогон переходить после проверки базового профиля.
