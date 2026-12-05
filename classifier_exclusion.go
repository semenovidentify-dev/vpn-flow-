package main

import "strings"

// Ignore only narrow, explicit negations of unpaid work and a known
// channel-service phrase when testing exclusions. Preserve other stop words.
func exclusionText(s string) string {
 padded := " " + s + " "
 for _, phrase := range []string{"не бесплатно","бартер не рассматриваем","бесплатно размещаем вакансии в нашем канале"} {
  needle := " " + phrase + " "
  for strings.Contains(padded, needle) { padded = strings.ReplaceAll(padded, needle, " ") }
 }
 return strings.TrimSpace(padded)
}
