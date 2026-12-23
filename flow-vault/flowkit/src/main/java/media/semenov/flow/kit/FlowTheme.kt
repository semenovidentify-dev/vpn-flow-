package media.semenov.flow.kit

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

val FlowOrange = Color(0xFFF97316)

@Composable
fun FlowTheme(content: @Composable () -> Unit) {
    val colors = if (isSystemInDarkTheme())
        darkColorScheme(
            primary = FlowOrange, onPrimary = Color(0xFF131313), primaryContainer = Color(0xFF423125),
            onPrimaryContainer = Color(0xFFFFC59A), secondary = Color(0xFFAAAAAA),
            secondaryContainer = Color(0xFF353535), onSecondaryContainer = Color(0xFFF7F7F7),
            background = Color(0xFF171717), onBackground = Color(0xFFF7F7F7),
            surface = Color(0xFF212121), onSurface = Color(0xFFF7F7F7),
            surfaceVariant = Color(0xFF292929), onSurfaceVariant = Color(0xFFAAAAAA),
            surfaceContainerHighest = Color(0xFF353535), outline = Color(0xFF555555), outlineVariant = Color(0xFF333333),
            error = Color(0xFFFF8686)
        )
    else lightColorScheme(
            primary = FlowOrange, onPrimary = Color(0xFF131313), primaryContainer = Color(0xFFFFE7D5),
            onPrimaryContainer = Color(0xFF542B0E), secondary = Color(0xFF6B6B6B),
            secondaryContainer = Color(0xFFECECEC), onSecondaryContainer = Color(0xFF131313),
            background = Color(0xFFFCFCFC), onBackground = Color(0xFF131313),
            surface = Color.White, onSurface = Color(0xFF131313),
            surfaceVariant = Color(0xFFF2F2F2), onSurfaceVariant = Color(0xFF6B6B6B),
            surfaceContainerHighest = Color(0xFFECECEC), outline = Color(0xFFBEBEBE), outlineVariant = Color(0xFFE7E7E7),
            error = Color(0xFFBF3232)
        )
    MaterialTheme(colorScheme = colors, shapes = Shapes(medium = RoundedCornerShape(22.dp)), content = content)
}
