import Foundation
import RevenueCat
import Shared

/// App Store subscriptions through RevenueCat, exposed to the shared Kotlin code as `StoreBridge`.
/// Needs the RevenueCat Swift package and the public App Store SDK key (starts with "appl_") in
/// Info.plist under `RevenueCatAPIKey` (see docs/MONETIZATION.md).
final class RevenueCatStoreBridge: NSObject, StoreBridge {
    private let entitlementId = "premium"

    /// nil when no key is configured, so the app runs without the App Store in development.
    static func make() -> RevenueCatStoreBridge? {
        guard let key = Bundle.main.object(forInfoDictionaryKey: "RevenueCatAPIKey") as? String, !key.isEmpty else {
            return nil
        }
        Purchases.configure(withAPIKey: key) // anonymous until identify()
        return RevenueCatStoreBridge()
    }

    func identify(appUserId: String?, completion: @escaping (String?) -> Void) {
        if let id = appUserId {
            if Purchases.shared.appUserID == id { completion(nil); return }
            Purchases.shared.logIn(id) { _, _, error in completion(error?.localizedDescription) }
        } else if !Purchases.shared.isAnonymous {
            Purchases.shared.logOut { _, error in completion(error?.localizedDescription) }
        } else {
            completion(nil)
        }
    }

    func loadPlans(completion: @escaping ([Plan]?, String?) -> Void) {
        Purchases.shared.getOfferings { offerings, error in
            guard let packages = offerings?.current?.availablePackages else {
                completion(nil, error?.localizedDescription ?? "No offering")
                return
            }
            let strings = I18n.shared.strings
            let plans = packages
                .filter { $0.packageType == .annual || $0.packageType == .monthly }
                .sorted { ($0.packageType == .annual ? 0 : 1) < ($1.packageType == .annual ? 0 : 1) }
                .map { pkg -> Plan in
                    let product = pkg.storeProduct
                    let annual = pkg.packageType == .annual
                    var perMonth: String? = nil
                    if annual, let monthly = product.localizedPricePerMonth {
                        perMonth = strings.perMonth.replacingOccurrences(of: "{price}", with: monthly)
                    }
                    return Plan(
                        id: pkg.identifier,
                        title: annual ? strings.planAnnual : strings.planMonthly,
                        priceLabel: product.localizedPriceString,
                        perMonthLabel: perMonth,
                        trialDays: Int32(Self.trialDays(product)),
                        isAnnual: annual
                    )
                }
            completion(plans, nil)
        }
    }

    func purchase(planId: String, completion: @escaping (String, String?) -> Void) {
        Purchases.shared.getOfferings { offerings, _ in
            guard let pkg = offerings?.current?.availablePackages.first(where: { $0.identifier == planId }) else {
                completion("failed", nil)
                return
            }
            Purchases.shared.purchase(package: pkg) { _, info, error, userCancelled in
                if userCancelled { completion("cancelled", nil); return }
                if let error = error { completion("failed", error.localizedDescription); return }
                let active = info?.entitlements[self.entitlementId]?.isActive == true
                completion(active ? "success" : "failed", nil)
            }
        }
    }

    func restore(completion: @escaping (String, String?) -> Void) {
        Purchases.shared.restorePurchases { info, error in
            if let error = error { completion("failed", error.localizedDescription); return }
            let active = info?.entitlements[self.entitlementId]?.isActive == true
            completion(active ? "success" : "failed", active ? nil : I18n.shared.strings.noPreviousPurchases)
        }
    }

    private static func trialDays(_ product: StoreProduct) -> Int {
        guard let intro = product.introductoryDiscount, intro.paymentMode == .freeTrial else { return 0 }
        let p = intro.subscriptionPeriod
        switch p.unit {
        case .day: return p.value
        case .week: return p.value * 7
        case .month: return p.value * 30
        case .year: return p.value * 365
        @unknown default: return 0
        }
    }
}
