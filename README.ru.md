<p align="center">
  <img src="docs/images/atlas.svg" alt="PoE2 Atlas — локальный анализ билдов Path of Building 2" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="https://github.com/imejaikin/poe2-atlas/releases/latest"><b>Скачать релиз</b></a> ·
  <a href="#установка-для-codex">Установка для Codex</a> ·
  <a href="#движок-и-поиск">Движок и поиск</a>
</p>

**Стоит ли менять кинжал, если у нового выше урон, но ниже скорость атаки?** Atlas читает сохранённый XML персонажа, проверяет замены на копии билда в Path of Building 2 и показывает, какие эффекты движок не учёл. Спросить можно прямо в чате через MCP или в терминале.

[Демонстрация 1.0.1](https://github.com/imejaikin/poe2-atlas/releases/download/v1.0.1/walkthrough.webm) · [Изменения версий справочника](README.md#check-sources-across-patches) · [Проверка цитат](docs/evaluation.md#checking-quoted-answers)

![Карта связки от Winter's Bite до Herald of Ice](docs/images/lab.png)

В версии 1.0 оптимизатор проверяет в PoB сочетания предметов, камней поддержки и одного общего пути в дереве пассивок. Задай бюджет очков в `points` и укажи `passive_node` из результатов `paths`. Сверяй неизвестные категории камней в `unknown_categories` с игрой.

## Проверка качества поиска

**В версии 1.2** добавились 36 вопросов из чата и 110 по мотивам обсуждений Reddit. На обеих выборках для разработки полнота поиска в первой пятёрке выросла. На 20 новых темах она осталась 82,5%. Можно [скачать отчёт](https://github.com/imejaikin/poe2-atlas/releases/download/v1.2.0/field.html) или [повторить эксперимент](docs/field-study.md). Команда `answers` проверяет цитаты и позволяет рецензенту оценить каждое утверждение модели.

Из корня исходного проекта выполните `python -X utf8 -m poe2_atlas eval --check --out build/eval` и откройте `build/eval/index.html`. Для этого режима нужны только Python 3.11+ и SQLite FTS5. Для сравнения пяти алгоритмов на собственном индексе добавьте `--profile local`.

[Разбор эксперимента](docs/evaluation.md) описывает происхождение 76 вопросов из диалога, четыре отдельных диагностических примера, замеры и ограничения. В CLI и MCP доступен поиск `rag` с параметром `mode=lexical_guided` без загрузки модели на этапе запроса.

## Локальная лаборатория

По умолчанию лаборатория открывается на английском. Выбери **RU** в правом верхнем углу. Браузер запомнит выбор. Встроенные вопросы можно искать на обоих языках. Для оценки поиска используются исходные формулировки. Названия игровых предметов и цитаты из источников сохранены в оригинале.

В релиз уже входят интерфейс, шрифты и значки. Для запуска в виртуальном окружении Python выполни

```sh
python -m pip install "poe2-atlas[lab] @ https://github.com/imejaikin/poe2-atlas/releases/download/v1.2.0/poe2_atlas-1.2.0-py3-none-any.whl"
python -m poe2_atlas lab
```

Для сборки из исходников установи Node.js и запусти из корня репозитория в виртуальном окружении Python

```sh
python -m pip install -e ".[lab]"
npm --prefix web ci --ignore-scripts
npm --prefix web run build
python -m poe2_atlas lab
```

Открой [127.0.0.1:8765](http://127.0.0.1:8765). В демо можно изучить ошибки поиска, выбор первого инструмента и учебную цепочку Winter’s Bite → Freeze → Shatter → Herald of Ice. Параметр `--report build/eval/report.json` загрузит результаты своего прогона. Для расчёта замен с заданными ценами и ограничениями в Optimizer нужны `--personal`, сохранение XML и настроенный PoB. [Подробнее о режиме и трассировке](README.md#explore-the-local-build-lab).

## Установка для Codex

Понадобятся **Python 3.11+** с `venv` и pip, curl и [Codex CLI](https://developers.openai.com/codex/mcp/). Проверь, что в терминале работает `codex --version`. Права администратора не нужны.

**Windows · PowerShell**

```powershell
curl.exe -fsSL https://github.com/imejaikin/poe2-atlas/releases/latest/download/install.py | python -I -
```

**macOS · Linux**

```sh
curl -fsSL https://github.com/imejaikin/poe2-atlas/releases/latest/download/install.py | python3 -I -
```

Команда запускает установщик из [последнего релиза](https://github.com/imejaikin/poe2-atlas/releases/latest). Можно сначала скачать и проверить `install.py`, затем запустить `python -I install.py`. Установщик сверит SHA-256 пакета, создаст отдельное окружение, проверит MCP-сервер с 16 инструментами и зарегистрирует его через `codex mcp add`.

**Открой новый чат Codex** и напиши «Вызови brief у poe2-atlas. Какой билд ты видишь?» Сначала увидишь учебный пример. Сохрани XML из PoB2 в `%USERPROFILE%\.poe2-atlas\build.xml` на Windows или `~/.poe2-atlas/build.xml` на macOS и Linux и повтори запрос. Пример доступен только в `brief`. [Движок PoB2 и индекс PoE2DB](#движок-и-поиск) подключаются отдельно.

<details>
<summary><b>Существующий билд, проверка и удаление</b></summary>

- Чтобы читать уже сохранённый XML, допиши в конец команды `--build "D:\Builds\My Shadow.xml"`. Установщик также учитывает переменные окружения Atlas.
- Проверь подключение через `codex mcp get poe2-atlas`. Если инструменты не появились, перезапусти Codex.
- Для проверки или обновления повтори ту же команду. Если имя занято другим подключением, добавь `--name atlas-alt`.
- Отключить сервер можно командой `codex mcp remove poe2-atlas`. После закрытия Atlas можно удалить только папку окружения `~/.poe2-atlas/runtime/poe2-atlas`. Сохрани XML и историю.

</details>

![Отчёт Atlas с характеристиками и сравнением двух комплектов оружия](docs/images/overview.png)

*Учебный Infiltrator 75-го уровня, расчёт PoB2 0.27.0. Во втором комплекте у Blade of Night из засады выше DPS при том же расходе маны. В таблице показана выбранная атака, весь урон комбинации нужно проверять отдельно.*

## О чём можно спросить

| Вопрос | Что проверит Atlas |
|---|---|
| Какой саппорт поставить в Blade of Night? | Найдёт совместимые камни и сравнит замены в движке PoB. |
| Куда потратить пять очков дерева? | Посчитает доступные пути от взятых узлов и покажет изменение характеристик. |
| Может ли на кинжале выпасть нужный мод? | Сверит базу, уровень предмета и занятые группы свойств. |
| Чем мой персонаж отличается от гайда? | Сопоставит ключевые умения и предметы с примерами из справочника. |

![Сравнение с гайдами и привязка поддержек к умениям и комплектам оружия](docs/images/links.png)

Отчёт, подсказки MCP и сообщения командной строки на английском. Поиск понимает русский и английский. Подбор связок лучше всего проработан для кинжалов, скрытности, заморозки и проколов.

## Быстрый старт

Нужен Python 3.11 или новее. Распакуй архив исходников или склонируй проект.

```powershell
git clone https://github.com/imejaikin/poe2-atlas.git
cd poe2-atlas
```

Из папки проекта запусти учебный пример и тесты. Интернет и установленная игра для этого не нужны.

```powershell
python -X utf8 -m poe2_atlas demo
python -X utf8 -m unittest discover -s tests
```

Для своего персонажа сохрани XML из PoB2 и укажи абсолютный путь в PowerShell.

```powershell
python -m venv .venv
$py = (Resolve-Path .venv\Scripts\python.exe).Path
& $py -m pip install .
$env:ATLAS_BUILD = 'D:\Builds\my-build.xml'
& $py -X utf8 -m poe2_atlas brief
codex mcp add atlas-example --env "ATLAS_BUILD=$env:ATLAS_BUILD" -- $py -B -X utf8 -m poe2_atlas serve
```

MCP только читает данные. Он возвращает сведения о персонаже в чат, и клиент может отправлять их поставщику модели. Историю создаёт CLI-команда `record`. Сравнение доступно через `diff`. Личные файлы хранятся вне проекта, по умолчанию в `~/.poe2-atlas`. Каталог можно задать переменной `ATLAS_HOME`.

## Движок и поиск

Расчёт урона требует Windows x64, доверенной переносной сборки [PoB2](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases) и файла `src/_SimpleGraphic.def.lua` из исходников соответствующей версии. Укажи каталог с `lua51.dll` в `ATLAS_POB`, путь к Lua-файлу в `ATLAS_GRAPHICS`. Для Codex добавь эти значения отдельными аргументами `--env` перед разделителем `--` в команде регистрации. Lua и DLL исполняются локально. Проверяй происхождение файлов.

С настроенным движком команда `poe2-atlas report` создаст отчёт, как на скриншотах выше. Открой файл `Atlas.html` в папке данных Atlas. Этот отчёт содержит сведения о твоём персонаже.

Для поиска по PoE2DB нужна отдельная загрузка. Перед ней ознакомься с условиями источников. Первая синхронизация запрашивает несколько сотен страниц с паузами и загружает модель. Повторный запуск использует кэш.

```powershell
& $py -m pip install ".[rag]"
& $py -X utf8 -m poe2_atlas sync-db
& $py -X utf8 -m poe2_atlas rag "как набрать славу" --limit 3
& $py -X utf8 -m poe2_atlas synergies --topic Eclipse --goal "урон после траты славы"
```

Подбор выдаёт гипотезы и ссылки. Проверяй включённый комплект оружия, условия срабатывания и нераспознанные эффекты. Отсутствие данных о совместимости обозначается `null`. Примеры гайдов и подробные страницы справочника охватывают часть игры. Для расчёта на другом персонаже передай его умение в `topic`.

[Все инструменты и параметры](README.md) · [Участие в разработке](CONTRIBUTING.md) · [Лицензия](LICENSE) · [Сторонние материалы](NOTICE.md)
