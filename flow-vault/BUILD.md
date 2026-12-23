# Сборка

JDK 17, Gradle 8.13, SDK 36. Wrapper не включён.

    gradle -p flow-vault testDebugUnitTest lintDebug assembleDebug

В CI debug-подпись на каждом запуске новая: обновление поверх может не установиться, а удаление приложения стирает данные. Перед этим делайте экспорт.
