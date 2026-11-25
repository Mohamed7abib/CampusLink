from django.contrib import admin

from .models import OrganizationProfile, PartnershipRequest, SponsorshipApplication, SponsorshipOpportunity

admin.site.register(OrganizationProfile)
admin.site.register(SponsorshipOpportunity)
admin.site.register(SponsorshipApplication)
admin.site.register(PartnershipRequest)
