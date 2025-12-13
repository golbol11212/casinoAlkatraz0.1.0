# game/views.py
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from decimal import Decimal
import json
import random
from django.urls import reverse # Убедитесь, что это импортировано!
from django.db.models import F

from game.models import GameAttempt
from pages.models import GameClick
from accounts.models import CustomUser


def case_silver(request):
    return render(request, 'game/case_silver.html')

def case_bronze(request):
    return render(request, 'game/case_bronze.html')

def case_gold(request):
    return render(request, 'game/case_gold.html')

def war(request):
    return render(request, 'game/war.html')

@csrf_exempt
@login_required
def open_case(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            case_type = data.get('case_type')
            amount = data.get('amount', 1)
            user = request.user
            individual_winnings = []
            case_cost = Decimal('0.00')
            winnings_range = (0.0, 0.0)

            print(f"Received data: {data}") # Отладочный вывод
            print(f"Received case_type: {case_type}") # Отладочный вывод

            if case_type == 'bronze':
                case_cost = Decimal('100.00')
                winnings_range = (10.0, 250.0) # Обновленный диапазон для бронзового кейса
            elif case_type == 'silver':
                case_cost = Decimal('500.00')
                winnings_range = (50.0, 1250.0) # Обновленный диапазон для серебряного кейса
            elif case_type == 'gold':
                case_cost = Decimal('2000.00')
                winnings_range = (100.0, 5000.0) # Обновленный диапазон для золотого кейса
            else:
                return JsonResponse({'status': 'error', 'message': 'Невідомий тип кейса.'}, status=400)

            total_cost = case_cost * amount

            if user.balance < total_cost:
                return JsonResponse({'status': 'error', 'message': 'Недостатньо коштів на основному балансі.'}, status=400)

            # Создаем GameClick перед изменением баланса
            game_click = GameClick.objects.create(
                user=user,
                game_name=f'case_{case_type}',
                target_url=request.path,
                current_balance=user.balance
            )

            user.balance -= total_cost
            
            total_winnings = Decimal('0.00')
            for _ in range(amount):
                win_amount = Decimal(str(random.uniform(winnings_range[0], winnings_range[1])))
                individual_winnings.append(float(win_amount))
                total_winnings += win_amount
                
                # Создаем GameAttempt для каждого открытого кейса
                GameAttempt.objects.create(
                    user=user,
                    game_name=f'case_{case_type}',
                    attempts_count=1,
                    game_score=win_amount,
                    result='win' if win_amount > case_cost else 'lose' # Можно уточнить логику win/lose
                )

            user.balance += total_winnings
            user.save()

            # Обновляем GameClick после всех изменений баланса
            game_click.new_balance = user.balance
            game_click.save()

            # Обновляем баланс в сессии
            request.session['balance'] = float(user.balance)
            request.session.modified = True

            return JsonResponse({
                'status': 'success',
                'individual_winnings': individual_winnings,
                'total_winnings': float(total_winnings),
                'new_main_balance': float(user.balance),
            })

        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Недійсний JSON.'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Дозволено лише POST запити.'}, status=405)


def craps(request):
    return render(request, 'game/craps.html')

@csrf_exempt
@login_required
def place_craps_bet(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            bet_amount = Decimal(str(data.get('bet_amount', 0)))
            user = request.user

            if bet_amount <= 0:
                return JsonResponse({'status': 'error', 'message': 'Сумма ставки должна быть больше нуля.'}, status=400)
            if user.balance < bet_amount:
                return JsonResponse({'status': 'error', 'message': 'Недостаточно средств на основном балансе.'}, status=400)

            # Создаем GameClick перед изменением баланса
            game_click = GameClick.objects.create(
                user=user,
                game_name='craps',
                target_url=request.path,
                current_balance=user.balance
            )

            user.balance -= bet_amount
            user.save()

            request.session['balance'] = float(user.balance)
            request.session['craps_game_click_id'] = game_click.id
            request.session.modified = True

            return JsonResponse({
                'status': 'success',
                'new_balance': float(user.balance),
                'game_click_id': game_click.id
            })
        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Недійсний JSON.'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
            return JsonResponse({'status': 'error', 'message': 'Дозволено лише POST запити.'}, status=405)

@csrf_exempt
@login_required
def roll_craps_dice(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            game_click_id = data.get('game_click_id')
            current_point = data.get('point')
            is_come_out_roll = data.get('is_come_out_roll', True)
            current_bet = Decimal(str(data.get('current_bet', 0)))
            user = request.user

            if not game_click_id:
                return JsonResponse({'status': 'error', 'message': 'Неверный ID GameClick.'}, status=400)
            
            try:
                game_click = GameClick.objects.get(id=game_click_id, user=user)
            except GameClick.DoesNotExist:
                return JsonResponse({'status': 'error', 'message': 'GameClick не найден.'}, status=400)

            d1 = random.randint(1, 6)
            d2 = random.randint(1, 6)
            roll_sum = d1 + d2

            message = f'Вы выбросили: {roll_sum}.'
            game_status = 'continue' # continue, new_round_win, new_round_lose
            new_point = current_point
            winnings = Decimal('0.00')
            
            if is_come_out_roll:
                if roll_sum == 7 or roll_sum == 11:
                    message += ' Pass Line выигрывает! Новый раунд начинается.'
                    game_status = 'new_round_win'
                    winnings = current_bet * 2
                    user.balance += winnings
                elif roll_sum == 2 or roll_sum == 3 or roll_sum == 12:
                    message += ' Craps! Pass Line проигрывает. Новый раунд начинается.'
                    game_status = 'new_round_lose'
                else:
                    new_point = roll_sum
                    is_come_out_roll = False
                    message += f' Point установлен на {new_point}. Выбросите {new_point} снова до 7.'
            else: # Point roll
                if roll_sum == current_point:
                    message += f' Вы выбросили Point ({current_point})! Pass Line выигрывает! Новый раунд начинается.'
                    game_status = 'new_round_win'
                    winnings = current_bet * 2
                    user.balance += winnings
                elif roll_sum == 7:
                    message += ' Вы выбросили 7. Pass Line проигрывает. Новый раунд начинается.'
                    game_status = 'new_round_lose'
                else:
                    message += f' Продолжайте бросать. Вам нужно {current_point}.'
            
            user.save()
            request.session['balance'] = float(user.balance)
            request.session.modified = True

            # Обновляем GameClick
            if game_status != 'continue':
                game_click.new_balance = user.balance
                game_click.save()
                del request.session['craps_game_click_id'] # Очищаем ID после завершения раунда
                request.session.modified = True

            # Создаем GameAttempt
            GameAttempt.objects.create(
                user=user,
                game_name='craps',
                attempts_count=1,
                game_score=winnings,
                result='win' if winnings > 0 else ('lose' if game_status == 'new_round_lose' else 'continue')
            )

            return JsonResponse({
                'status': 'success',
                'dice_roll': [d1, d2],
                'roll_sum': roll_sum,
                'message': message,
                'game_status': game_status,
                'point': new_point,
                'is_come_out_roll': is_come_out_roll,
                'new_balance': float(user.balance)
            })

        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Недійсний JSON.'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Дозволено лише POST запити.'}, status=405)


def fortune(request):
    return render(request, 'game/fortune.html')

@csrf_exempt
@login_required
def spin_fortune(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            bet_amount = Decimal(str(data.get('bet_amount', 0)))
            game_click_id = data.get('game_click_id')
            user = request.user

            if bet_amount <= 0:
                return JsonResponse({'status': 'error', 'message': 'Сумма ставки должна быть больше нуля.'}, status=400)
            if user.balance < bet_amount:
                return JsonResponse({'status': 'error', 'message': 'Недостаточно средств на основном балансе.'}, status=400)

            # Если это первый спин в раунде, создаем GameClick
            if not game_click_id:
                game_click = GameClick.objects.create(
                    user=user,
                    game_name='fortune',
                    target_url=request.path,
                    current_balance=user.balance
                )
                game_click_id = game_click.id
            else:
                try:
                    game_click = GameClick.objects.get(id=game_click_id, user=user)
                except GameClick.DoesNotExist:
                    return JsonResponse({'status': 'error', 'message': 'GameClick не найден.'}, status=400)

            user.balance -= bet_amount
            
            symbols = ['🍒', '🍋', '🍊', '🍇', '🍉', '🔔', '⭐']
            payouts = {
                '🍒': 2, '🍋': 2, '🍊': 2,
                '🍇': 5, '🍉': 5, '🔔': 10,
                '⭐': 50
            }

            s1 = random.choice(symbols)
            s2 = random.choice(symbols)
            s3 = random.choice(symbols)

            message = 'Попробуйте еще раз!'
            win_amount = Decimal('0.00')
            game_status = 'lose'

            if s1 == s2 and s2 == s3:
                win_multiplier = payouts[s1]
                win_amount = bet_amount * Decimal(str(win_multiplier))
                user.balance += win_amount
                message = f'Вы выиграли {win_amount.toFixed(2)}!'
                game_status = 'win'
            
            user.save()
            request.session['balance'] = float(user.balance)
            request.session['fortune_game_click_id'] = game_click_id # Обновляем ID в сессии
            request.session.modified = True

            # Обновляем GameClick
            game_click.new_balance = user.balance
            game_click.save()

            # Создаем GameAttempt
            GameAttempt.objects.create(
                user=user,
                game_name='fortune',
                attempts_count=1,
                game_score=win_amount,
                result=game_status
            )

            return JsonResponse({
                'status': game_status,
                'symbols': [s1, s2, s3],
                'message': message,
                'new_balance': float(user.balance),
                'game_click_id': game_click_id # Возвращаем game_click_id
            })

        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Недійсний JSON.'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Дозволено лише POST запити.'}, status=405)


def punto_banco(request):
    return render(request, 'game/punto_banco.html')

@csrf_exempt
@login_required
def place_punto_banco_bet(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            bet_amount = Decimal(str(data.get('bet_amount', 0)))
            bet_type = data.get('bet_type')
            user = request.user

            if bet_amount <= 0:
                return JsonResponse({'status': 'error', 'message': 'Сумма ставки должна быть больше нуля.'}, status=400)
            if user.balance < bet_amount:
                return JsonResponse({'status': 'error', 'message': 'Недостаточно средств на основном балансе.'}, status=400)
            if bet_type not in ['player', 'banker', 'tie']:
                return JsonResponse({'status': 'error', 'message': 'Неверный тип ставки.'}, status=400)

            game_click = GameClick.objects.create(
                user=user,
                game_name='punto_banco',
                target_url=request.path,
                current_balance=user.balance
            )

            user.balance -= bet_amount
            user.save()

            request.session['balance'] = float(user.balance)
            request.session['punto_banco_game_click_id'] = game_click.id
            request.session.modified = True

            return JsonResponse({
                'status': 'success',
                'new_balance': float(user.balance),
                'game_click_id': game_click.id
            })
        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Недійсний JSON.'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Дозволено лише POST запити.'}, status=405)


def Blackjack(request):
    # GameClick создается функцией track_game_click при переходе на эту страницу
    return render(request, 'game/Blackjack.html')

@csrf_exempt
@login_required
def deal_punto_banco(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            game_click_id = data.get('game_click_id')
            bet_type = data.get('bet_type')
            bet_amount = Decimal(str(data.get('bet_amount', 0)))
            user = request.user

            if not game_click_id:
                return JsonResponse({'status': 'error', 'message': 'Неверный ID GameClick.'}, status=400)
            
            try:
                game_click = GameClick.objects.get(id=game_click_id, user=user)
            except GameClick.DoesNotExist:
                return JsonResponse({'status': 'error', 'message': 'GameClick не найден.'}, status=400)

            # Game Logic for Punto Banco
            ranks = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
            suits = ['♥', '♦', '♣', '♠']
            deck = []
            for _ in range(6): # 6 decks
                for suit in suits:
                    for rank in ranks:
                        deck.append({'rank': rank, 'suit': suit})
            random.shuffle(deck)

            def get_card_value(card):
                if card['rank'] in ['10', 'J', 'Q', 'K']: return 0
                if card['rank'] == 'A': return 1
                return int(card['rank'])

            def calculate_hand_value(hand):
                return sum(get_card_value(card) for card in hand) % 10

            player_hand = [deck.pop(), deck.pop()]
            banker_hand = [deck.pop(), deck.pop()]

            player_score = calculate_hand_value(player_hand)
            banker_score = calculate_hand_value(banker_hand)

            # Natural win check
            if player_score >= 8 or banker_score >= 8:
                pass # Go directly to endgame
            else:
                player_drew_card = None
                # Player's third card rule
                if player_score <= 5:
                    player_card = deck.pop()
                    player_hand.append(player_card)
                    player_drew_card = get_card_value(player_card)
                    player_score = calculate_hand_value(player_hand) # Recalculate after drawing
                
                # Banker's third card rule
                banker_draw = False
                if player_drew_card is None: # Player did not draw a third card
                    if banker_score <= 5:
                        banker_draw = True
                else: # Player drew a third card
                    if banker_score <= 2:
                        banker_draw = True
                    elif banker_score == 3 and player_drew_card != 8:
                        banker_draw = True
                    elif banker_score == 4 and player_drew_card in [2, 3, 4, 5, 6, 7]:
                        banker_draw = True
                    elif banker_score == 5 and player_drew_card in [4, 5, 6, 7]:
                        banker_draw = True
                    elif banker_score == 6 and player_drew_card in [6, 7]:
                        banker_draw = True
                
                if banker_draw:
                    banker_hand.append(deck.pop())
                    banker_score = calculate_hand_value(banker_hand) # Recalculate after drawing

            message = ""
            win_amount = Decimal('0.00')
            game_status = 'lose'
            winner = ''

            if player_score > banker_score:
                winner = 'player'
            elif banker_score > player_score:
                winner = 'banker'
            else:
                winner = 'tie'

            if winner == bet_type:
                if winner == 'player':
                    win_amount = bet_amount * 2
                    message = f'Player wins! You receive {win_amount:.2f}.'
                elif winner == 'banker':
                    win_amount = bet_amount * Decimal('2') * Decimal('0.95') # 5% commission
                    message = f'Banker wins! You receive {win_amount:.2f} (after 5% commission). '
                else: # Tie
                    win_amount = bet_amount * 9 # 8 to 1 payout
                    message = f'It\'s a Tie! You receive {win_amount:.2f}.'
                user.balance += win_amount
                game_status = 'win'
            else:
                message = f'You lost. The winner was: {winner}.'
            
            user.save()
            request.session['balance'] = float(user.balance)
            request.session.modified = True

            game_click.new_balance = user.balance
            game_click.save()

            GameAttempt.objects.create(
                user=user,
                game_name='punto_banco',
                attempts_count=1,
                game_score=win_amount,
                result=game_status
            )

            return JsonResponse({
                'status': 'success',
                'player_hand': player_hand,
                'banker_hand': banker_hand,
                'player_score': player_score,
                'banker_score': banker_score,
                'message': message,
                'new_balance': float(user.balance),
                'winner': winner
            })
            
            user.save()
            request.session['balance'] = float(user.balance)
            request.session.modified = True

            game_click.new_balance = user.balance
            game_click.save()

            GameAttempt.objects.create(
                user=user,
                game_name='punto_banco',
                attempts_count=1,
                game_score=win_amount,
                result=game_status
            )

            return JsonResponse({
                'status': 'success',
                'player_hand': player_hand_symbols,
                'banker_hand': banker_hand_symbols,
                'player_score': player_score,
                'banker_score': banker_score,
                'message': message,
                'new_balance': float(user.balance),
                'winner': winner
            })

        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Недійсний JSON.'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Дозволено лише POST запити.'}, status=405)

def roulette(request):
    # GameClick создается функцией track_game_click при переходе на эту страницу
    return render(request, 'game/roulette.html')

def blingo(request):
    if request.user.is_authenticated:
        user = request.user
        today = timezone.now().date()

        # Daily reset logic
        if user.last_blingo_play_date != today:
            user.blingo_plays_today = 0
            user.blingo_balance = 1000
            user.last_blingo_play_date = today
            user.save()

        # The check for plays is now handled by JavaScript
        game_name = 'blingo'
        try:
            game_click = GameClick.objects.create(
                user=request.user,
                game_name=game_name,
                target_url=request.path,
                current_balance=request.user.blingo_balance
            )
            request.session['last_game_click_id'] = game_click.id
            request.session.modified = True
        except Exception as e:
            print(f"Ошибка при сохранении GameClick для Blingo (поиск чисел): {e}")
            request.session['last_game_click_id'] = None
    return render(request, 'game/blingo.html')

def blinko(request):
    if not request.user.is_authenticated:
        return redirect('login')

    user = request.user
    today = timezone.now().date()

    # Daily reset logic
    if user.last_blinko_play_date != today:
        user.blinko_plays_today = 0
        user.last_blinko_play_date = today
        user.save()

    # Check attempts before incrementing
    if user.blinko_plays_today >= 3:
        messages.error(request, 'Вы уже использовали все свои попытки в Plinko на сегодня.')
        return redirect('index')
    
    # Increment on every page visit
    user.blinko_plays_today += 1
    user.save()

    # Logic to create GameClick for tracking balance
    game_name = 'blinko'
    try:
        game_click = GameClick.objects.create(
            user=request.user,
            game_name=game_name,
            target_url=request.path,
            current_balance=request.user.blinko_balance
        )
        request.session['blinko_game_click_id'] = game_click.id
    except Exception as e:
        print(f"Ошибка при сохранении GameClick для Plinko: {e}")
        request.session['blinko_game_click_id'] = None
    
    context = {
        'attempts_today': user.blinko_plays_today,
        'max_attempts': 3
    }
    return render(request, 'game/blinko.html', context)


@csrf_exempt
@login_required
def start_blingo_play(request):
    if request.method == 'POST':
        user = CustomUser.objects.get(pk=request.user.pk)
        today = timezone.now().date()
        if user.last_blingo_play_date != today:
            user.blingo_plays_today = 0
            user.last_blingo_play_date = today
            user.save()

        if user.blingo_plays_today < 3:
            user.blingo_plays_today += 1
            user.save()
            return JsonResponse({'status': 'success', 'plays_remaining': 3 - user.blingo_plays_today})
        else:
            return JsonResponse({'status': 'failure', 'message': 'Вы уже использовали все свои попытки в Blingo на сегодня.'})
    return JsonResponse({'status': 'error', 'message': 'Only POST allowed'}, status=405)


@login_required
def check_blingo_attempts(request):
    user = CustomUser.objects.get(pk=request.user.pk)
    today = timezone.now().date()
    if user.last_blingo_play_date != today:
        user.blingo_plays_today = 0
        user.last_blingo_play_date = today
        user.save()
    
    can_play = user.blingo_plays_today < 3
    return JsonResponse({
        'can_play': can_play,
        'attempts_today': user.blingo_plays_today,
        'max_attempts': 3
    })

@csrf_exempt
@login_required
def save_game_attempt(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            game_score = data.get('game_score', 0)
            
            # Add winnings to the main balance
            request.user.balance += Decimal(str(game_score))
            request.user.save()

            attempt = GameAttempt.objects.create(
                user=request.user,
                game_name='blingo',
                attempts_count=data.get('attempts_count', 0),
                game_score=game_score,
                result=data.get('result', 'unknown')
            )
            return JsonResponse({
                'status': 'success', 
                'attempt_id': attempt.id,
                'new_balance': float(request.user.balance)
            })
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Only POST allowed'}, status=405)


@csrf_exempt
@login_required
def save_blinko_score(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            game_score = data.get('game_score', 0)
            game_name_from_js = data.get('game_name', 'blinko')

            if game_name_from_js != 'blinko':
                return JsonResponse({'status': 'error', 'message': 'Invalid game_name for Blinko (Plinko) save.'}, status=400)

            result = data.get('result', 'manual_exit')

            # Add winnings to the main balance
            request.user.balance += Decimal(str(game_score))
            request.user.save()
            
            # Update the session with the new main balance
            request.session['balance'] = float(request.user.balance)
            request.session.modified = True

            GameAttempt.objects.create(
                user=request.user,
                game_name=game_name_from_js,
                game_score=game_score,
                result=result,
                attempts_count=1
            )

            blinko_game_click_id = request.session.get('blinko_game_click_id')
            if blinko_game_click_id:
                try:
                    game_click = GameClick.objects.get(id=blinko_game_click_id, user=request.user, game_name='blinko')
                    # The `new_balance` in GameClick will now store the updated main balance
                    game_click.new_balance = request.user.balance
                    game_click.save()
                    
                    del request.session['blinko_game_click_id']
                    request.session.modified = True
                except GameClick.DoesNotExist:
                    print(f"Предупреждение: GameClick с ID {blinko_game_click_id} не найден для Plinko.")
                except Exception as e:
                    print(f"Ошибка при обновлении GameClick для Plinko: {e}")

            if 'blinko_attempt_counted' in request.session:
                del request.session['blinko_attempt_counted']
                request.session.modified = True

            return JsonResponse({
                'status': 'success',
                'new_balance': float(request.user.balance),
                'redirect_url': reverse('index')
            })
        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Invalid JSON'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Only POST allowed'}, status=405)


@login_required
def update_redirect(request):
    if request.method == 'POST':
        game_name_from_post = request.POST.get('game_name')
        balance_param = request.POST.get('new_balance') or request.POST.get('balance')

        game_click_id = request.session.get('last_game_click_id')
        
        updated_successfully = False
        message = 'Ошибка: Не удалось обновить баланс.'
        new_balance_value = None
        redirect_url = None

        if game_click_id and balance_param is not None:
            try:
                game_click = GameClick.objects.get(id=game_click_id, user=request.user)
                new_user_balance = Decimal(balance_param)

                if game_click.game_name == 'blingo':
                    # Calculate the winnings
                    winnings = new_user_balance - game_click.current_balance
                    # Add winnings to the main balance
                    request.user.balance += winnings
                    # Update the blingo_balance to the new value after the game
                    request.user.blingo_balance = new_user_balance
                    request.session['blingo_balance'] = float(new_user_balance)
                    request.session['balance'] = float(request.user.balance)
                else:
                    request.user.balance = new_user_balance
                    request.session['balance'] = float(new_user_balance)
                
                request.user.save()
                request.session.modified = True

                game_click.new_balance = new_user_balance
                game_click.save()

                del request.session['last_game_click_id']
                if 'last_game_name' in request.session:
                    del request.session['last_game_name']
                request.session.modified = True

                updated_successfully = True
                message = f'Баланс для {game_click.game_name} обновлен.'
                new_balance_value = float(new_user_balance)
                redirect_url = reverse('index')

                if game_click.game_name == 'blingo' and 'blingo_attempt_counted' in request.session:
                    del request.session['blingo_attempt_counted']
                    request.session.modified = True

            except GameClick.DoesNotExist:
                message = 'GameClick не найден, но баланс мог быть обновлен.'
                # Fallback logic to update balance anyway
            except (ValueError, AttributeError) as e:
                message = f"Ошибка при обновлении баланса: {str(e)}"
        
        if not updated_successfully and balance_param is not None:
            try:
                new_user_balance = Decimal(balance_param)
                if game_name_from_post == 'blingo':
                    # This is a fallback, the logic with GameClick should be the primary one.
                    # It's harder to calculate winnings here without the initial balance.
                    # For simplicity, we'll just update the blingo_balance.
                    # A better implementation would ensure GameClick always exists.
                    request.user.blingo_balance = new_user_balance
                else:
                    request.user.balance = new_user_balance
                request.user.save()
                updated_successfully = True
                message = f'Баланс пользователя обновлен (без GameClick). Имя игры: {game_name_from_post}.'
                new_balance_value = float(new_user_balance)
                redirect_url = reverse('index')
            except (ValueError, AttributeError) as e:
                message = f"Ошибка при обновлении баланса пользователя: {str(e)}"

        if updated_successfully:
            return JsonResponse({
                'status': 'success',
                'message': message,
                'new_balance': new_balance_value,
                'redirect_url': redirect_url
            })
        else:
            return JsonResponse({'status': 'error', 'message': message}, status=400)

    return JsonResponse({'status': 'error', 'message': 'Ожидается POST запрос.'}, status=400)


@login_required
def reset_blinko_attempts(request):
    user = request.user
    user.blinko_plays_today = 0
    user.last_blinko_play_date = None # Set to None to ensure a reset on next visit
    user.save()
    messages.success(request, 'Ваши попытки для игры Blinko были успешно сброшены.')
    return redirect('index')

@csrf_exempt
@login_required
def update_blackjack_balance(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            balance_str = data.get('balance')
            
            if not balance_str:
                return JsonResponse({'status': 'error', 'message': 'Balance parameter is required'}, status=400)
            
            new_balance = Decimal(str(balance_str))
            game_click_id = request.session.get('last_game_click_id')
            
            updated_successfully = False
            message = 'Ошибка: Не удалось обновить баланс.'
            new_balance_value = None

            if game_click_id:
                try:
                    game_click = GameClick.objects.get(id=game_click_id, user=request.user)
                    request.user.balance = new_balance
                    request.user.save()
                    
                    request.session['balance'] = float(new_balance)
                    request.session.modified = True

                    game_click.new_balance = new_balance
                    game_click.total = new_balance - game_click.current_balance
                    game_click.save()

                    del request.session['last_game_click_id']
                    if 'last_game_name' in request.session:
                        del request.session['last_game_name']
                    request.session.modified = True

                    updated_successfully = True
                    message = f'Баланс для {game_click.game_name} обновлен.'
                    new_balance_value = float(new_balance)

                except GameClick.DoesNotExist:
                    message = 'GameClick не найден, но баланс мог быть обновлен.'
                except (ValueError, AttributeError) as e:
                    message = f"Ошибка при обновлении баланса: {str(e)}"
            
            if not updated_successfully:
                try:
                    request.user.balance = new_balance
                    request.user.save()
                    updated_successfully = True
                    message = 'Баланс пользователя обновлен (без GameClick).'
                    new_balance_value = float(new_balance)
                    
                    request.session['balance'] = float(new_balance)
                    request.session.modified = True
                    
                except (ValueError, AttributeError) as e:
                    message = f"Ошибка при обновлении баланса пользователя: {str(e)}"

            if updated_successfully:
                return JsonResponse({
                    'status': 'success',
                    'message': message,
                    'new_balance': new_balance_value
                })
            else:
                return JsonResponse({'status': 'error', 'message': message}, status=400)
                
        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Invalid JSON'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    
    return JsonResponse({'status': 'error', 'message': 'Only POST requests are allowed'}, status=405)


@csrf_exempt
@login_required
def start_war_round(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            bet_amount = Decimal(str(data.get('bet_amount', 0)))
            user = request.user

            if bet_amount <= 0:
                return JsonResponse({'status': 'error', 'message': 'Сумма ставки должна быть больше нуля.'}, status=400)
            if user.balance < bet_amount:
                return JsonResponse({'status': 'error', 'message': 'Недостаточно средств на основном балансе.'}, status=400)

            game_click = GameClick.objects.create(
                user=user,
                game_name='war',
                target_url=request.path,
                current_balance=user.balance
            )

            user.balance -= bet_amount
            user.save()

            request.session['balance'] = float(user.balance)
            request.session['war_game_click_id'] = game_click.id
            request.session.modified = True

            # Логика раздачи карт
            ranks = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
            suits = ['♥', '♦', '♣', '♠']
            deck = []
            for _ in range(6): # 6 колод
                for suit in suits:
                    for rank in ranks:
                        deck.append({'rank': rank, 'suit': suit, 'value': ranks.index(rank)})
            random.shuffle(deck)

            player_card = deck.pop()
            dealer_card = deck.pop()

            message = ""
            result = ""
            winnings = Decimal('0.00')

            if player_card['value'] > dealer_card['value']:
                winnings = bet_amount * 2
                user.balance += winnings
                message = f'Ваша карта старше! Вы выиграли ${winnings:.2f}!'
                result = 'win'
            elif dealer_card['value'] > player_card['value']:
                message = 'Карта дилера старше. Вы проиграли.'
                result = 'lose'
            else:
                message = 'Карты равны! Объявляется ВОЙНА!'
                result = 'war'
            
            user.save()
            request.session['balance'] = float(user.balance)
            request.session.modified = True

            # Обновляем GameClick только если раунд завершен (не война)
            if result != 'war':
                game_click.new_balance = user.balance
                game_click.save()
                del request.session['war_game_click_id']
                request.session.modified = True

            GameAttempt.objects.create(
                user=user,
                game_name='war',
                attempts_count=1,
                game_score=winnings,
                result=result
            )

            return JsonResponse({
                'status': 'success',
                'player_card': player_card,
                'dealer_card': dealer_card,
                'message': message,
                'result': result,
                'new_balance': float(user.balance),
                'game_click_id': game_click.id
            })

        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Недійсний JSON.'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Дозволено лише POST запити.'}, status=405)


@csrf_exempt
@login_required
def go_to_war(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            initial_bet_amount = Decimal(str(data.get('initial_bet_amount', 0)))
            game_click_id = data.get('game_click_id')
            user = request.user

            war_bet_amount = initial_bet_amount # Удваиваем ставку
            total_bet = initial_bet_amount + war_bet_amount

            if user.balance < war_bet_amount: # Проверяем, хватает ли на удвоение
                return JsonResponse({'status': 'error', 'message': 'Недостаточно средств для удвоения ставки.'}, status=400)

            try:
                game_click = GameClick.objects.get(id=game_click_id, user=user)
            except GameClick.DoesNotExist:
                return JsonResponse({'status': 'error', 'message': 'GameClick не найден.'}, status=400)

            user.balance -= war_bet_amount # Снимаем дополнительную ставку
            user.save()

            request.session['balance'] = float(user.balance)
            request.session.modified = True

            # Логика "Войны"
            ranks = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
            suits = ['♥', '♦', '♣', '♠']
            deck = []
            for _ in range(6): # 6 колод
                for suit in suits:
                    for rank in ranks:
                        deck.append({'rank': rank, 'suit': suit, 'value': ranks.index(rank)})
            random.shuffle(deck)

            # "Сжигаем" три карты
            for _ in range(3):
                if deck: deck.pop()

            player_war_card = deck.pop()
            dealer_war_card = deck.pop()

            message = ""
            result = ""
            winnings = Decimal('0.00')

            if player_war_card['value'] > dealer_war_card['value']:
                winnings = initial_bet_amount * 2 + war_bet_amount # Выигрыш по первоначальной + возврат обеих ставок
                user.balance += winnings
                message = f'Ваша военная карта старше! Вы выиграли войну и получили ${winnings:.2f}!'
                result = 'win'
            else:
                message = 'Военная карта дилера старше или снова равенство. Вы проиграли войну.'
                result = 'lose'
            
            user.save()
            request.session['balance'] = float(user.balance)
            request.session.modified = True

            game_click.new_balance = user.balance
            game_click.save()
            del request.session['war_game_click_id']
            request.session.modified = True

            GameAttempt.objects.create(
                user=user,
                game_name='war',
                attempts_count=1,
                game_score=winnings,
                result=result
            )

            return JsonResponse({
                'status': 'success',
                'player_war_card': player_war_card,
                'dealer_war_card': dealer_war_card,
                'message': message,
                'result': result,
                'new_balance': float(user.balance)
            })

        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Недійсний JSON.'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Дозволено лише POST запити.'}, status=405)


@csrf_exempt
@login_required
def surrender_war(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            initial_bet_amount = Decimal(str(data.get('initial_bet_amount', 0)))
            game_click_id = data.get('game_click_id')
            user = request.user

            try:
                game_click = GameClick.objects.get(id=game_click_id, user=user)
            except GameClick.DoesNotExist:
                return JsonResponse({'status': 'error', 'message': 'GameClick не найден.'}, status=400)

            winnings = initial_bet_amount / 2 # Возвращаем половину ставки
            user.balance += winnings
            user.save()

            request.session['balance'] = float(user.balance)
            request.session.modified = True

            game_click.new_balance = user.balance
            game_click.save()
            del request.session['war_game_click_id']
            request.session.modified = True

            GameAttempt.objects.create(
                user=user,
                game_name='war',
                attempts_count=1,
                game_score=winnings,
                result='surrender'
            )

            return JsonResponse({
                'status': 'success',
                'message': f'Вы сдались. Половина ставки (${winnings:.2f}) возвращена.',
                'new_balance': float(user.balance)
            })

        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Недійсний JSON.'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Дозволено лишь POST запросы.'}, status=405)

@csrf_exempt
@login_required
def update_roulette_balance(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            balance_str = data.get('balance')
            
            if not balance_str:
                return JsonResponse({'status': 'error', 'message': 'Balance parameter is required'}, status=400)
            
            new_balance = Decimal(str(balance_str))
            game_click_id = request.session.get('last_game_click_id')
            game_name_from_post = data.get('game_name', 'roulette')  # по умолчанию roulette
            
            updated_successfully = False
            message = 'Ошибка: Не удалось обновить баланс.'
            new_balance_value = None

            # Логика с GameClick (как в update_redirect)
            if game_click_id and balance_str is not None:
                try:
                    game_click = GameClick.objects.get(id=game_click_id, user=request.user)
                    new_user_balance = new_balance

                    if game_click.game_name == 'blingo':
                        # Calculate the winnings
                        winnings = new_user_balance - game_click.current_balance
                        # Add winnings to the main balance
                        request.user.balance += winnings
                        # Update the blingo_balance to the new value after the game
                        request.user.blingo_balance = new_user_balance
                        request.session['blingo_balance'] = float(new_user_balance)
                        request.session['balance'] = float(request.user.balance)
                    else:
                        # Для рулетки и других игр
                        request.user.balance = new_user_balance
                        request.session['balance'] = float(new_user_balance)
                    
                    request.user.save()
                    request.session.modified = True

                    # Обновляем GameClick
                    game_click.new_balance = new_user_balance
                    game_click.total = new_user_balance - game_click.current_balance
                    game_click.save()

                    # Очищаем сессию
                    del request.session['last_game_click_id']
                    if 'last_game_name' in request.session:
                        del request.session['last_game_name']
                    request.session.modified = True

                    updated_successfully = True
                    message = f'Баланс для {game_click.game_name} обновлен.'
                    new_balance_value = float(new_user_balance)

                    if game_click.game_name == 'blingo' and 'blingo_attempt_counted' in request.session:
                        del request.session['blingo_attempt_counted']
                        request.session.modified = True

                except GameClick.DoesNotExist:
                    message = 'GameClick не найден, но баланс мог быть обновлен.'
                    # Fallback логика ниже
                except (ValueError, AttributeError) as e:
                    message = f"Ошибка при обновлении баланса: {str(e)}"
            
            # Fallback логика если GameClick не найден
            if not updated_successfully and balance_str is not None:
                try:
                    new_user_balance = new_balance
                    if game_name_from_post == 'blingo':
                        request.user.blingo_balance = new_user_balance
                    else:
                        request.user.balance = new_user_balance
                    request.user.save()
                    updated_successfully = True
                    message = f'Баланс пользователя обновлен (без GameClick). Имя игры: {game_name_from_post}.'
                    new_balance_value = float(new_user_balance)
                    
                    # Обновляем сессию
                    request.session['balance'] = float(new_user_balance)
                    request.session.modified = True
                    
                except (ValueError, AttributeError) as e:
                    message = f"Ошибка при обновлении баланса пользователя: {str(e)}"

            if updated_successfully:
                return JsonResponse({
                    'status': 'success',
                    'message': message,
                    'new_balance': new_balance_value
                })
            else:
                return JsonResponse({'status': 'error', 'message': message}, status=400)
                
        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Invalid JSON'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    
    return JsonResponse({'status': 'error', 'message': 'Only POST requests are allowed'}, status=405)
