# Underscore name: Frappe reads every public module attribute as a hook.
from sidra_realestate import branding as _branding

app_name = "sidra_realestate"
# Product name and wordmark come from branding.py only (decisions G17-G19).
app_title = _branding.BRAND_NAME
app_logo_url = _branding.LOGO
app_publisher = "Mohamoud Abdullahi Sheikh"
app_description = (
	"Berjaya: real estate on ERPNext for Sidra Homes - land and house sales, Murabaha / "
	"installment contracts, construction projects, brokerage"
)
app_email = "mohamoud.abdullahi1988@gmail.com"
app_license = "proprietary"

# ERPNext must be installed on the site before this app.
required_apps = ["erpnext"]

# ------------------------------------------------------------------
# Fixtures: roles from SRS v2.0 section 5. Contract profiles are created
# by install.py (only when missing), never overwritten on migrate.
# ------------------------------------------------------------------
fixtures = [
	{"dt": "Role", "filters": [["role_name", "like", "Sidra %"]]},
]

# White-label (sidra_realestate/branding.py): the product icon on the apps screen and rail,
# with the Real Estate and Construction sections from dock/ and sidebar/.
add_to_apps_screen = [
	{
		"name": app_name,
		"logo": _branding.APP_ICON,
		"title": _branding.BRAND_NAME,
		# The staff front page: the Berjaya interface (www/berjaya.py, decision G21; it replaces /sidra
		# of G15). With System Settings "Default App" set to this app (branding.py), staff land on it
		# after signing in.
		"route": "/berjaya",
		# The app's door back into the desk, shown under its icon on the apps screen.
		"desk_route": "/desk/sidra-sale-contract",
		"has_permission": "sidra_realestate.branding.has_app_permission",
		"sequence_id": 0,
	}
]

website_context = {
	"favicon": _branding.ICON,
	"splash_image": _branding.LOGO,
}

# Berjaya look for the sign-in pages (decision G20: charcoal and terracotta). The stylesheet is
# scoped to the login page, so other website pages are unchanged; Frappe's page is not edited.
web_include_css = ["/assets/sidra_realestate/css/berjaya-login.css"]

# The Berjaya interface (www/berjaya.py, frontend/): a single-page app, so every path under
# /berjaya is served by the one page and routed in the browser.
website_route_rules = [
	{"from_route": "/berjaya/<path:app_path>", "to_route": "berjaya"},
]

after_install = "sidra_realestate.install.after_install"
after_migrate = "sidra_realestate.install.after_migrate"

# ------------------------------------------------------------------
# Scheduled jobs
# ------------------------------------------------------------------
scheduler_events = {
	"daily": [
		"sidra_realestate.services.reservations.expire_reservations",
		"sidra_realestate.services.prices.refresh_current_prices",
		"sidra_realestate.sidra_sales.doctype.sidra_title_transfer.sidra_title_transfer.refresh_title_states",
		"sidra_realestate.sidra_sales.doctype.sidra_sale_quotation.sidra_sale_quotation.expire_quotations",
		# G32: identity access ends after the General Manager's last day.
		"sidra_realestate.sidra_sales.doctype.sidra_kyc_access_request.sidra_kyc_access_request.expire_access",
	],
}


# Scoped Desk presentation fixes, loaded without changing Frappe core.
app_include_js = ["/assets/sidra_realestate/js/desk_forms.js"]

# Decision G36 (24 Nov 2026): staff use Desk with normal Frappe permissions, so the G24 redirect
# from Desk to Berjaya is gone. Opening Desk must not open buyer identity records (G32): a share of
# a KYC record is refused wherever it is made, Desk included.
doc_events = {
	"Payment Entry": {
		# G50: payment notices. Berjaya prepares drafts only; Finance submits in ERPNext and only
		# the General Manager cancels a linked entry (payment_entry_hooks.py).
		"validate": "sidra_realestate.payment_entry_hooks.validate",
		"before_submit": [
			"sidra_realestate.services.agreement_invoices.validate_installment_allocation",
			"sidra_realestate.payment_entry_hooks.before_submit",
		],
		"on_submit": "sidra_realestate.payment_entry_hooks.on_submit",
		"before_cancel": "sidra_realestate.payment_entry_hooks.before_cancel",
		"on_cancel": "sidra_realestate.payment_entry_hooks.on_cancel",
	},
	"DocShare": {"validate": "sidra_realestate.identity_access.refuse_kyc_share"},
	# G41: no depreciation entry until Finance approves the method, lives and accounts.
	"Journal Entry": {"before_submit": "sidra_realestate.services.assets.refuse_depreciation_entry"},
	# G42: no ledger-posting stock move for a house store until Finance approves the accounts.
	"Stock Entry": {"before_submit": "sidra_realestate.services.construction_stores.refuse_site_stock_move"},
	"Purchase Receipt": {
		"before_submit": "sidra_realestate.services.construction_stores.refuse_site_stock_move"
	},
	"Delivery Note": {
		"before_submit": "sidra_realestate.services.construction_stores.refuse_site_stock_move"
	},
	"Stock Reconciliation": {
		"before_submit": "sidra_realestate.services.construction_stores.refuse_site_stock_move"
	},
	"Purchase Invoice": {
		"before_submit": "sidra_realestate.services.construction_stores.refuse_site_stock_move"
	},
	"Sales Invoice": {
		"before_submit": "sidra_realestate.services.construction_stores.refuse_site_stock_move"
	},
	# G40: Sidra sales also appear in ERPNext Selling (records only).
	"Sidra Sale Quotation": {
		"on_submit": "sidra_realestate.services.erpnext_selling.quotation_submitted",
		"on_cancel": "sidra_realestate.services.erpnext_selling.quotation_cancelled",
	},
	"Sidra Sale Contract": {
		"on_submit": "sidra_realestate.services.erpnext_selling.contract_submitted",
		"on_cancel": "sidra_realestate.services.erpnext_selling.contract_cancelled",
		"validate": "sidra_realestate.phone_hooks.normalise_phone_fields",  # G49
	},
	"Quotation": {
		"before_cancel": "sidra_realestate.services.erpnext_selling.protect_copy",
		"before_insert": "sidra_realestate.services.desk_permissions.refuse_hand_made",
	},
	"Sales Order": {
		"before_cancel": "sidra_realestate.services.erpnext_selling.protect_copy",
		"before_insert": "sidra_realestate.services.desk_permissions.refuse_hand_made",
	},
	# G49: Somaliland mobile numbers are stored as +252… so WhatsApp and Call buttons work.
	"Contact": {"validate": "sidra_realestate.phone_hooks.normalise_phone_fields"},
	"Customer": {"validate": "sidra_realestate.phone_hooks.normalise_phone_fields"},
	"Lead": {"validate": "sidra_realestate.phone_hooks.normalise_phone_fields"},
	"Sidra Customer KYC": {"validate": "sidra_realestate.phone_hooks.normalise_phone_fields"},
}

# G50: a user who cannot read the agreement cannot read its payment notices.
has_permission = {
	"Sidra Payment Notice": "sidra_realestate.services.payment_notices.has_permission",
}
permission_query_conditions = {
	"Sidra Payment Notice": "sidra_realestate.services.payment_notices.query_conditions",
}
