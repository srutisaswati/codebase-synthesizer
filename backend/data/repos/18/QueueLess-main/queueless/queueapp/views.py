# from django.shortcuts import render, redirect
# from .models import Service, Token
# from django.contrib.auth import authenticate, login
# from django.contrib.auth.decorators import login_required
# from django.contrib.auth.models import User
# from django.contrib import messages


# # ---------------- LOGIN PAGE ----------------

# def login_page(request):

#     if request.method == "POST":

#         username = request.POST.get("username")
#         password = request.POST.get("password")

#         user = authenticate(request, username=username, password=password)

#         if user is not None:
#             login(request, user)
#             messages.success(request, "Login successful!")
#             return redirect('dashboard')
#         else:
#             messages.error(request, "Invalid username or password")

#     return render(request, "login.html")


# # ---------------- REGISTER / CREATE ACCOUNT ----------------

# def register(request):

#     if request.method == "POST":

#         username = request.POST.get("username")
#         password = request.POST.get("password")

#         if User.objects.filter(username=username).exists():
#             messages.error(request, "Username already exists")
#         else:
#             User.objects.create_user(username=username, password=password)
#             messages.success(request, "Account created successfully")
#             return redirect('login')

#     return render(request, "register.html")


# # ---------------- TOKEN GENERATION PAGE ----------------

# @login_required
# def home(request):

#     services = Service.objects.all()

#     if request.method == "POST":

#         name = request.POST.get("name")
#         service_id = request.POST.get("service")

#         service = Service.objects.get(id=service_id)

#         last_token = Token.objects.filter(service=service).order_by('-token_number').first()

#         if last_token:
#             token_number = last_token.token_number + 1
#         else:
#             token_number = 1

#         Token.objects.create(
#             service=service,
#             token_number=token_number,
#             user_name=name
#         )

#         waiting_count = Token.objects.filter(service=service,status='waiting').count()
#         estimated_time = waiting_count * 3
#         return render(request, "token_success.html", {
#             "token": token_number,
#             "estimated_time": estimated_time@login_required
#             def home(request):
            
#                 services = Service.objects.all()
            
#                 if request.method == "POST":
            
#                     name = request.POST.get("name")
#                     service_id = request.POST.get("service")
            
#                     service = Service.objects.get(id=service_id)
            
#                     last_token = Token.objects.filter(service=service).order_by('-token_number').first()
            
#                     if last_token:
#                         token_number = last_token.token_number + 1
#                     else:
#                         token_number = 1
            
#                     Token.objects.create(
#                         service=service,
#                         token_number=token_number,
#                         user_name=name
#                     )
            
#                     return render(request, "token_success.html", {"token": token_number})
            
# })

#     return render(request, "home.html", {"services": services})


# # ---------------- QUEUE DASHBOARD ----------------

# @login_required
# def queue_dashboard(request):

#     waiting_tokens = Token.objects.filter(status='waiting').order_by('token_number')
#     serving_token = Token.objects.filter(status='serving').first()

#     waiting_count = Token.objects.filter(status='waiting').count()
#     serving_count = Token.objects.filter(status='serving').count()
#     completed_count = Token.objects.filter(status='completed').count()

#     return render(request, 'dashboard.html', {
#         'waiting_tokens': waiting_tokens,
#         'serving_token': serving_token,
#         'waiting_count': waiting_count,
#         'serving_count': serving_count,
#         'completed_count': completed_count
#     })


# # ---------------- CALL NEXT TOKEN ----------------

# @login_required
# def call_next_token(request):

#     current = Token.objects.filter(status='serving').first()

#     if current:
#         current.status = 'completed'
#         current.save()

#     next_token = Token.objects.filter(status='waiting').order_by('token_number').first()

#     if next_token:
#         next_token.status = 'serving'
#         next_token.save()

#     return redirect('dashboard')


# def queue_display(request):

#     serving_token = Token.objects.filter(status='serving').first()

#     next_tokens = Token.objects.filter(status='waiting').order_by('token_number')[:5]

#     return render(request, "display.html", {
#         "serving_token": serving_token,
#         "next_tokens": next_tokens
#     })


# @login_required
# def queue_history(request):

#     completed_tokens = Token.objects.filter(status='completed').order_by('-token_number')

#     return render(request, "history.html", {
#         "completed_tokens": completed_tokens
#     })


# from django.http import JsonResponse


# def queue_status(request):

#     serving = Token.objects.filter(status='serving').first()

#     waiting = Token.objects.filter(status='waiting').order_by('token_number')

#     waiting_list = []

#     for token in waiting:
#         waiting_list.append({
#             "token": token.token_number,
#             "name": token.user_name,
#             "service": token.service.name
#         })

#     return JsonResponse({
#         "serving": serving.token_number if serving else None,
#         "waiting": waiting_list
#     })



from django.shortcuts import render, redirect
from .models import Service, Token
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse
from django.contrib.auth import logout


# ---------------- LOGIN PAGE ----------------

def login_page(request):

    if request.method == "POST":

        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)

            if user.is_superuser:
                return redirect("/admin/")
            else:
                return redirect("dashboard")

        else:
            messages.error(request, "Invalid username or password")

    return render(request, "login.html")


# ---------------- REGISTER / CREATE ACCOUNT ----------------

def register(request):

    if request.method == "POST":

        username = request.POST.get("username")
        password = request.POST.get("password")

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists")
        else:
            User.objects.create_user(username=username, password=password)
            messages.success(request, "Account created successfully")
            return redirect('login')

    return render(request, "register.html")


# ---------------- TOKEN GENERATION PAGE ----------------

@login_required
def home(request):

    services = Service.objects.all()

    if request.method == "POST":

        name = request.POST.get("name")
        service_id = request.POST.get("service")

        service = Service.objects.get(id=service_id)

        last_token = Token.objects.filter(service=service).order_by('-token_number').first()

        if last_token:
            token_number = last_token.token_number + 1
        else:
            token_number = 1

        Token.objects.create(
            service=service,
            token_number=token_number,
            user_name=name
        )

        # Estimated waiting time
        waiting_count = Token.objects.filter(service=service, status='waiting').count()
        estimated_time = waiting_count * 3

        return render(request, "token_success.html", {
            "token": token_number,
            "estimated_time": estimated_time
        })

    return render(request, "home.html", {"services": services})


# ---------------- QUEUE DASHBOARD ----------------

@login_required
def queue_dashboard(request):

    waiting_tokens = Token.objects.filter(status='waiting').order_by('token_number')
    serving_token = Token.objects.filter(status='serving').first()

    waiting_count = Token.objects.filter(status='waiting').count()
    serving_count = Token.objects.filter(status='serving').count()
    completed_count = Token.objects.filter(status='completed').count()

    return render(request, 'dashboard.html', {
        'waiting_tokens': waiting_tokens,
        'serving_token': serving_token,
        'waiting_count': waiting_count,
        'serving_count': serving_count,
        'completed_count': completed_count
    })


# ---------------- CALL NEXT TOKEN ----------------

@login_required
def call_next_token(request):

    current = Token.objects.filter(status='serving').first()

    if current:
        current.status = 'completed'
        current.save()

    next_token = Token.objects.filter(status='waiting').order_by('token_number').first()

    if next_token:
        next_token.status = 'serving'
        next_token.save()

    return redirect('dashboard')


# ---------------- DISPLAY SCREEN ----------------

def queue_display(request):

    serving_token = Token.objects.filter(status='serving').first()

    next_tokens = Token.objects.filter(status='waiting').order_by('token_number')[:5]

    return render(request, "display.html", {
        "serving_token": serving_token,
        "next_tokens": next_tokens
    })


# ---------------- QUEUE HISTORY ----------------

@login_required
def queue_history(request):

    completed_tokens = Token.objects.filter(status='completed').order_by('-token_number')

    return render(request, "history.html", {
        "completed_tokens": completed_tokens
    })


# ---------------- LIVE QUEUE STATUS (AJAX) ----------------

def queue_status(request):

    serving = Token.objects.filter(status='serving').first()

    waiting = Token.objects.filter(status='waiting').order_by('token_number')

    waiting_list = []

    for token in waiting:
        waiting_list.append({
            "token": token.token_number,
            "name": token.user_name,
            "service": token.service.name
        })

    return JsonResponse({
        "serving": serving.token_number if serving else None,
        "waiting": waiting_list
    })

def logout_view(request):
    logout(request)
    return render(request, "logout.html")