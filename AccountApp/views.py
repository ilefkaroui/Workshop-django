from django.http import HttpResponse
from django.shortcuts import render

# Create your views here.
def homePage(request, name):
    return HttpResponse(f"Hello, {name}!")
