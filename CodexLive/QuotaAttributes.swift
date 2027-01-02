import ActivityKit
import Foundation

struct CodexQuotaActivityAttributes: ActivityAttributes {
    typealias Window = QuotaData.Window
    typealias Media = QuotaData.Media
    typealias ContentState = QuotaData.ContentState
    let name: String
}
