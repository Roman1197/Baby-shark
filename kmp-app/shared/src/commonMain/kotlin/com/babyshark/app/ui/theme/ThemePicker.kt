package com.babyshark.app.ui.theme

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.babyshark.app.i18n.LocalStrings

/** Horizontal row of theme cards: three swatch dots plus a name. */
@Composable
fun ThemePicker(selected: AppTheme, onSelect: (AppTheme) -> Unit) {
    val s = LocalStrings.current
    // Same order as AppTheme.entries.
    val names = listOf(s.themePeach, s.themeApricot, s.themeHoney, s.themeRose, s.themeLavender, s.themeNight)
    LazyRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        items(AppTheme.entries) { t ->
            val isSel = t == selected
            Column(
                Modifier.width(96.dp)
                    .background(t.scheme.background, RoundedCornerShape(18.dp))
                    .border(if (isSel) 2.dp else 1.dp, if (isSel) t.scheme.primary else t.scheme.outline, RoundedCornerShape(18.dp))
                    .clickable(role = Role.RadioButton) { onSelect(t) }
                    .padding(10.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Box(contentAlignment = Alignment.Center) {
                    Box(Modifier.size(width = 62.dp, height = 26.dp)) {
                        t.swatch.forEachIndexed { i, c ->
                            Box(Modifier.offset(x = (i * 18).dp).size(26.dp).background(c, CircleShape).border(2.dp, t.scheme.surface, CircleShape))
                        }
                    }
                    if (isSel) Icon(Icons.Filled.Check, "Selected", tint = t.scheme.onPrimary,
                        modifier = Modifier.size(18.dp).background(t.scheme.primary, CircleShape).padding(2.dp))
                }
                Spacer(Modifier.height(6.dp))
                Text(names.getOrElse(t.ordinal) { t.label }, style = MaterialTheme.typography.labelSmall, color = t.scheme.onBackground, textAlign = TextAlign.Center)
            }
        }
    }
}
