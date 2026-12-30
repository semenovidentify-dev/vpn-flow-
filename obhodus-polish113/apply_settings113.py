from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1]);out=Path(sys.argv[2])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
files={}
def edit(name,fn):
 p=next(root.rglob(name));before=sha(p);s=p.read_text();p.write_text(fn(s));files[str(p.relative_to(root))]={'before':before,'after':sha(p)}
def main(s):
 s=replace(s,'''                SmartConnectionSettingsRow334()
            }
            if (youtubeSettings != null) {
                Spacer(Modifier.height(24.dp))
                YoutubeExperimentSettingsCard353(youtubeSettings)
            }
            Spacer(Modifier.height(24.dp))''','''                SmartConnectionSettingsRow334()
                if (youtubeSettings != null) YoutubeExperimentSettingsCard353(youtubeSettings,embedded=true)
            }
            Spacer(Modifier.height(12.dp))''')
 s=replace(s,'                AwgUpdateSectionRc()\n','')
 s=replace(s,'PdfSettingsRow(stringResource(Res.string.flow_notifications_title), "", ObhodusPdfIcons.Notifications, true)','PdfSettingsRow(stringResource(Res.string.flow_notifications_title), stringResource(Res.string.flow_notifications_summary), ObhodusPdfIcons.Notifications, true)')
 s=replace(s,'PdfSettingsRow("Панель управления", "", ObhodusPdfIcons.Settings, true)','PdfSettingsRow("Панель управления", "Управление пользователями", ObhodusPdfIcons.Settings, true)')
 s=replace(s,'                }\n            }\n            val systemVpnMode by OlcboxVpnState.systemVpnMode.collectAsState()','                }\n                AwgUpdateSectionRc()\n            }\n            val systemVpnMode by OlcboxVpnState.systemVpnMode.collectAsState()')
 s=replace(s,'''            }
        }
    }
}


@Composable
private fun ObhodusErrorJournal''','''            }
        }
        Spacer(Modifier.width(8.dp))
        SettingsChevron113(enabled)
    }
}


@Composable
private fun ObhodusErrorJournal''')
 s=replace(s,'''            Text("Авто-LTE", style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                color = scheme.onSurface)''','''            Text("Авто-LTE", style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                color = scheme.onSurface)
            Text("VPN при переходе на LTE",style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)''')
 return s+'''
@Composable
internal fun SettingsChevron113(enabled:Boolean=true,description:String?=null){
    Icon(ObhodusPdfIcons.Chevron,description,tint=MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha=if(enabled).45f else .20f),modifier=Modifier.size(24.dp))
}
'''
edit('AndroidAppSettingsSheets.kt',main)
edit('AwgUpdateSectionRc.kt',lambda s:replace(s,'if(!compact)Icon(ObhodusPdfIcons.Chevron,action,tint=scheme.onSurfaceVariant)','SettingsChevron113(!busy&&sourceReady!=null,action)'))
edit('AccessUi110.kt',lambda s:replace(replace(s,'Icon(I.Chevron,null,tint=MaterialTheme.colorScheme.onSurfaceVariant)','SettingsChevron113()'),'Icon(I.Chevron,null,tint=scheme.onSurfaceVariant)','SettingsChevron113()'))
edit('ObhodusPdfIcons.kt',lambda s:replace(s,'M10 3H14L14.7 5.6 17 6.9 19.6 6.2 21.6 9.7 19.7 11.6 19.7 12.4 21.6 14.3 19.6 17.8 17 17.1 14.7 18.4 14 21H10L9.3 18.4 7 17.1 4.4 17.8 2.4 14.3 4.3 12.4 4.3 11.6 2.4 9.7 4.4 6.2 7 6.9 9.3 5.6Z','M10.125 3H13.875L14.53 5.6 16.69 6.9 19.125 6.2 21 9.7 19.22 11.6 19.22 12.4 21 14.3 19.125 17.8 16.69 17.1 14.53 18.4 13.875 21H10.125L9.47 18.4 7.31 17.1 4.875 17.8 3 14.3 4.78 12.4 4.78 11.6 3 9.7 4.875 6.2 7.31 6.9 9.47 5.6Z'))
assert files=={'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AccessUi110.kt': {'after': 'b54ad2e7297b244edc37f4fac631b7f958ea5e3a53f45269f9ef1ff8240e00b2', 'before': '7f8370248eb551acec50f6db52ca3c8bf8f5134b916fdf578d92fc86a437d170'}, 'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt': {'after': '2b1824dc8094cd45ca4dcd448c2d2c515f16ca07af81e78f84e60893345f7d52', 'before': '374a4822c3bfce313f21f935315a33fa88381ca894ac94767d7ed43dfd8a8952'}, 'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AwgUpdateSectionRc.kt': {'after': '56d9092d32b174deff74179dff994c210e48845629fdfb4042efd95ec4f58d14', 'before': 'ed3888c0f1635ba99e33cede2e1274c8d3c864e9b50193407d13fe6336cc18fc'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/icons/ObhodusPdfIcons.kt': {'after': 'f457ddadb577c53410d2203a42df80bbfbe04752b2eb279f8c67761a1984add8', 'before': '5ca2ed75e034f752a0999774a2e86247ba9a84d38bee55c5cc69dcb9e857b96f'}}
out.write_text(json.dumps({'settings_files':files,'grouped_switches':True,'updates_last':True,'navigation_chevrons':True,'useful_subtitles':True,'square_gear':True,'routing_unchanged':True},indent=2,sort_keys=True)+'\n')
print('OBHODUS113_SETTINGS_PRESENTATION_PASS')
