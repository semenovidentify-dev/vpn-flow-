package org.olcbox.app.ui.activities
fun main(){
 val active=YoutubeExperimentUiState353(enabled=true,mode=YoutubeLocalModeUi353.LocalWifiActive,
   lastAppliedEpochMillis=12345L,canUpdateOnCurrentNetwork=true)
 check(YoutubeExperimentCopy353.mode(active)!="Подключено")
 check(YoutubeExperimentCopy353.mode(active.copy(mediaConfirmed=true))=="Трафик YouTube подтверждён")
 check(YoutubeExperimentCopy353.strategy(active.copy(strategyUpdate=YoutubeStrategyUpdateUi353.Applied))=="Видео не проверено")
 check(YoutubeExperimentCopy353.strategy(active.copy(strategyUpdate=YoutubeStrategyUpdateUi353.Applied,mediaConfirmed=true))=="Трафик YouTube подтверждён")
 check(YoutubeExperimentCopy353.mode(active.copy(enabled=false,mediaConfirmed=true))=="Выключено")
 check(YoutubeExperimentCopy353.mode(active.copy(mode=YoutubeLocalModeUi353.Held,mediaConfirmed=true))=="Не подключено")
 println("AWG_YT_TRUTHFUL_STATUS_PASS")
}
