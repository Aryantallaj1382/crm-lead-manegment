
ROLE_PERMISSIONS = {
    "marketing_manager": [
        "projects.view",
        "projects.create",
        "projects.update",
        "marketing.view",
        "marketing.campaigns.manage",
        "marketing.attribution.view",
        "marketing.checklists.view",
        "reports.marketing.view",
"contacts.view",
"contacts.create",
"contacts.update",
"contacts.delete",
    ],


    "sales_manager": [

"sales.activities.update_all",

        "leads.update",
        "leads.view_all",
        "leads.create",
        "leads.assign",
        "leads.update",
        "leads.export",
        "projects.view",
        "projects.create",
        "projects.update",
        "projects.manage_members",
        "sales.activities.view_all",
        "sales.activities.create",
        "sales.pipeline.manage",
        "sales.opportunities.manage",
        "sales.proposals.manage",
        "reports.sales.view_all",
        "users.manage",
        "settings.custom_fields.manage",
        "audit.view",
        "sales.activities.assign",
    ],

    "sales_expert": [
"leads.update",
        "leads.view_all",
"sales.pipeline.manage",
        "leads.create",
        "leads.assign",
        "leads.update",
        "leads.export",
        "leads.view_assigned",
"sales.activities.view_assigned",


        "leads.create",
        "sales.activities.view_own",
        "sales.activities.create",
        "sales.activities.update_own",
        "reports.sales.view_own",
"sales.activities.update_assigned",
    ],
}
