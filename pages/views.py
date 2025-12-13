# pages/views.py

from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_protect
from .models import GameClick
from decimal import Decimal # Добавим Decimal для current_balance
from django.utils import timezone
from django.http import JsonResponse


def home_page(request):
    return render(request, 'pages/index.html')

def about_page(request):
    return render(request, 'pages/about.html')

def ads_info_page(request):
    return render(request, 'pages/ads_info.html')

def choose_option_page(request):
    return render(request, 'pages/choose_option.html')

def payment_options_page(request):
    return render(request, 'pages/payment_options.html')

def card_payment_page(request):
    return render(request, 'pages/card_payment.html')

def crypto_payment_page(request):
    return render(request, 'pages/crypto_payment.html')

def mobile_payment_page(request):
    return render(request, 'pages/mobile_payment.html')

from django.contrib.auth.decorators import login_required
from decimal import Decimal
import json

def watch_ads_page(request):
    return render(request, 'pages/watch_ads.html')

@login_required
@csrf_protect
def start_watching_ads(request):
    if request.method == 'POST':
        num_ads = int(request.POST.get('num_ads', 1))
        cost_per_ad = Decimal('100.00')
        total_cost = num_ads * cost_per_ad
        duration_per_ad = 10
        total_duration = num_ads * duration_per_ad

        if request.user.balance >= total_cost:
            request.user.balance -= total_cost
            request.user.save()

            request.session['watching_ads'] = True
            request.session['num_ads_to_watch'] = num_ads
            request.session['ads_start_time'] = timezone.now().timestamp()
            request.session['total_ads_duration'] = total_duration
            request.session.modified = True

            return redirect('watch-ads')
        else:
            # Можно добавить сообщение об ошибке, если баланс недостаточен
            return render(request, 'pages/ads_info.html', {'error_message': 'Недостаточно средств для покупки рекламы.'})
    return redirect('ads_info')

@login_required
@csrf_protect
def complete_ad_watching(request):
    if request.method == 'POST' and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        if request.session.get('watching_ads'):
            num_ads = request.session.get('num_ads_to_watch', 0)
            reward_per_ad = Decimal('100.00')
            total_reward = num_ads * reward_per_ad

            request.user.balance += total_reward
            request.user.save()

            del request.session['watching_ads']
            del request.session['num_ads_to_watch']
            del request.session['ads_start_time']
            del request.session['total_ads_duration']
            request.session.modified = True

            return JsonResponse({'status': 'success', 'message': f'Вы заработали {total_reward} монет!'})
        return JsonResponse({'status': 'error', 'message': 'Просмотр рекламы не был инициирован.'}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Неверный запрос.'}, status=400)

@csrf_protect # Используем декоратор для POST запросов
def track_game_click(request):
    if request.method == 'POST':
        game_name = request.POST.get('game_name')
        target_url = request.POST.get('target_url')

        # Берем текущий баланс из сессии, если он есть, иначе 0
        # Важно: баланс в сессии должен быть Decimal, если хотите точное сравнение,
        # иначе преобразуйте к Decimal при создании GameClick.
        current_balance = request.session.get('balance', Decimal('0.00')) # Приводим к Decimal

        game_click = GameClick.objects.create(
            user=request.user if request.user.is_authenticated else None,
            game_name=game_name,
            target_url=target_url,
            current_balance=Decimal(str(current_balance)), # Убедимся, что это Decimal
            new_balance=Decimal('0.00'),                    # пока 0, обновится позже
            total=Decimal('0.00')                           # пересчитается в save()
        )
        request.session['last_game_click_id'] = game_click.id
        request.session.modified = True # Обязательно, чтобы сохранить изменения в сессии

        return redirect(target_url)
    return redirect('home')
