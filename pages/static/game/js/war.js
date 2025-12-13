const suits = ['♠', '♥', '♦', '♣'];
const values = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A'];
const cardRankMap = {
    '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9, '10': 10,
    'J': 11, 'Q': 12, 'K': 13, 'A': 14
};

let deck = [];
let playerCard = null;
let dealerCard = null;
let gameOver = true;
let currentBet = 0;
let bankAmount = parseFloat(document.getElementById('bank-amount').textContent) || 0;
let gameClickId = null; // Для отслеживания сессии игры

// DOM элементы
const dealerCardsEl = document.getElementById('dealer-cards');
const playerCardsEl = document.getElementById('player-cards');
const messageEl = document.getElementById('message');
const startGameBtn = document.getElementById('start-game-btn');
const goToWarBtn = document.getElementById('go-to-war-btn');
const surrenderBtn = document.getElementById('surrender-btn');
const newGameBtn = document.getElementById('new-game-btn');
const exitBtn = document.getElementById('exit-btn');
const bankAmountEl = document.getElementById('bank-amount');
const betButtons = document.querySelectorAll('.bet-btn');

// Сохраняем баланс при уходе со страницы
window.addEventListener('beforeunload', () => {
    updateBalanceOnServer(bankAmount, 'war');
});

function createCardElement(card, isHidden = false) {
    const cardEl = document.createElement('div');
    cardEl.classList.add('card');
    if (card.suit === '♥' || card.suit === '♦') {
        cardEl.classList.add('red');
    }
    if (isHidden) {
        cardEl.classList.add('hidden-card');
    }
    
    cardEl.innerHTML = `
        <div class="card-inner">
            <div class="card-face card-back"></div>
            <div class="card-face card-front">
                <div class="card-content">
                    <span class="corner-value top-left">${card.value}<span class="suit">${card.suit}</span></span>
                    <span class="center-value">${card.value === '10' ? '10' : card.value}</span>
                    <span class="corner-value bottom-right">${card.value}<span class="suit">${card.suit}</span></span>
                </div>
            </div>
        </div>
    `;
    return cardEl;
}

function createDeck() {
    const newDeck = [];
    // Используем 6 колод для казино
    for (let i = 0; i < 6; i++) {
        for (let suit of suits) {
            for (let value of values) {
                newDeck.push({ suit, value, rank: cardRankMap[value] });
            }
        }
    }
    return newDeck;
}

function shuffleDeck(deckToShuffle) {
    for (let i = deckToShuffle.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [deckToShuffle[i], deckToShuffle[j]] = [deckToShuffle[j], deckToShuffle[i]];
    }
}

function drawCard() {
    if (deck.length === 0) {
        deck = createDeck();
        shuffleDeck(deck);
    }
    return deck.pop();
}

function updateDisplay(showDealerCard = false) {
    dealerCardsEl.innerHTML = '';
    playerCardsEl.innerHTML = '';

    if (dealerCard) {
        const dealerCardEl = createCardElement(dealerCard, !showDealerCard);
        dealerCardsEl.appendChild(dealerCardEl);
        setTimeout(() => {
            dealerCardEl.classList.add('dealt');
            if (showDealerCard) {
                dealerCardEl.querySelector('.card-inner').style.transform = 'rotateY(0deg)';
            }
        }, 50);
    }

    if (playerCard) {
        const playerCardEl = createCardElement(playerCard);
        playerCardsEl.appendChild(playerCardEl);
        setTimeout(() => playerCardEl.classList.add('dealt'), 100);
    }

    bankAmountEl.textContent = bankAmount.toFixed(2);
    updateActionButtons();
}

function updateBank() {
    bankAmountEl.textContent = bankAmount.toFixed(2);
    updateBalanceOnServer(bankAmount, 'war');
}

function updateBetButtons() {
    betButtons.forEach(btn => {
        const bet = parseFloat(btn.dataset.bet);
        btn.classList.toggle('active', bet === currentBet);
        btn.disabled = !gameOver || (bet > bankAmount);
    });
    startGameBtn.disabled = gameOver && currentBet === 0;
}

function updateActionButtons(state = 'initial') {
    startGameBtn.disabled = true;
    goToWarBtn.disabled = true;
    surrenderBtn.disabled = true;
    newGameBtn.disabled = false; // Всегда доступна для начала новой игры или сброса

    if (gameOver) {
        startGameBtn.disabled = currentBet === 0;
        betButtons.forEach(btn => btn.disabled = (parseFloat(btn.dataset.bet) > bankAmount));
    } else {
        betButtons.forEach(btn => btn.disabled = true);
        if (state === 'war_choice') {
            goToWarBtn.disabled = (currentBet * 2 > bankAmount); // Нельзя идти на войну, если не хватает денег
            surrenderBtn.disabled = false;
        } else if (state === 'round_active') {
            // В основном раунде нет других действий, кроме ожидания результата
        }
    }
}

function resetGame() {
    playerCard = null;
    dealerCard = null;
    currentBet = 0;
    gameOver = true;
    messageEl.textContent = 'Сделайте вашу ставку, чтобы начать новую игру.';
    dealerCardsEl.innerHTML = '';
    playerCardsEl.innerHTML = '';
    updateBetButtons();
    updateActionButtons();
}

async function startGame() {
    if (currentBet <= 0) {
        messageEl.textContent = 'Пожалуйста, сделайте вашу ставку.';
        return;
    }
    if (currentBet > bankAmount) {
        messageEl.textContent = 'Недостаточно средств на балансе.';
        return;
    }

    messageEl.textContent = 'Раздача карт...';
    gameOver = false;
    updateActionButtons('round_active');
    betButtons.forEach(btn => btn.disabled = true); // Отключаем кнопки ставок во время игры

    try {
        const response = await fetch('/game/start_war_round/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({ bet_amount: currentBet, game_click_id: gameClickId })
        });
        const data = await response.json();

        if (data.status === 'success') {
            bankAmount = data.new_balance;
            gameClickId = data.game_click_id; // Обновляем gameClickId
            playerCard = data.player_card;
            dealerCard = data.dealer_card;
            updateDisplay(false); // Сначала скрываем карту дилера

            setTimeout(() => {
                revealDealerCard(); // Показываем карту дилера
                setTimeout(() => {
                    handleRoundResult(data.result, data.message);
                }, 1000); // Задержка для анимации
            }, 1000); // Задержка перед показом карты дилера
            
        } else {
            messageEl.textContent = data.message;
            bankAmount = data.new_balance; // Обновляем баланс, если он изменился из-за ошибки
            updateBank();
            gameOver = true;
            updateBetButtons();
            updateActionButtons();
        }
    } catch (error) {
        console.error('Ошибка при начале раунда:', error);
        messageEl.textContent = 'Произошла ошибка. Попробуйте еще раз.';
        gameOver = true;
        updateBetButtons();
        updateActionButtons();
    }
}

function revealDealerCard() {
    const hiddenCardEl = dealerCardsEl.querySelector('.card.hidden-card');
    if (hiddenCardEl) {
        hiddenCardEl.querySelector('.card-inner').style.transform = 'rotateY(0deg)'; // Переворачиваем карту
        hiddenCardEl.classList.remove('hidden-card'); // Удаляем класс скрытой карты
        // Нет необходимости в setTimeout для display: flex, так как card-front уже содержит контент
        updateDisplay(true); // Теперь показываем карту дилера
    } else {
        updateDisplay(true);
    }
}

async function handleRoundResult(result, message) {
    messageEl.textContent = message;
    bankAmountEl.textContent = bankAmount.toFixed(2); // Обновляем баланс после выигрыша/проигрыша

    if (result === 'war') {
        messageEl.classList.add('push');
        updateActionButtons('war_choice');
    } else {
        gameOver = true;
        if (result === 'win') {
            messageEl.classList.add('win');
        } else if (result === 'lose') {
            messageEl.classList.add('lose');
        }
        updateBetButtons();
        updateActionButtons();
    }
}

async function goToWar() {
    if (currentBet * 2 > bankAmount) {
        messageEl.textContent = 'Недостаточно средств для удвоения ставки.';
        return;
    }

    messageEl.textContent = 'Идем на войну! Сжигаем карты и раздаем новые...';
    updateActionButtons('round_active'); // Отключаем кнопки во время войны

    try {
        const response = await fetch('/game/go_to_war/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({ initial_bet_amount: currentBet, game_click_id: gameClickId })
        });
        const data = await response.json();

        if (data.status === 'success') {
            bankAmount = data.new_balance;
            playerCard = data.player_war_card;
            dealerCard = data.dealer_war_card;
            
            // Очищаем старые карты и показываем только военные
            dealerCardsEl.innerHTML = '';
            playerCardsEl.innerHTML = '';
            
            const dealerWarCardEl = createCardElement(dealerCard, false); // Карта дилера сразу открыта
            dealerCardsEl.appendChild(dealerWarCardEl);
            setTimeout(() => dealerWarCardEl.classList.add('dealt'), 50);

            const playerWarCardEl = createCardElement(playerCard);
            playerCardsEl.appendChild(playerWarCardEl);
            setTimeout(() => playerWarCardEl.classList.add('dealt'), 100);

            setTimeout(() => {
                messageEl.textContent = data.message;
                bankAmountEl.textContent = bankAmount.toFixed(2);
                gameOver = true;
                if (data.result === 'win') {
                    messageEl.classList.add('win');
                } else if (data.result === 'lose') {
                    messageEl.classList.add('lose');
                }
                updateBetButtons();
                updateActionButtons();
            }, 1000); // Задержка для анимации
            
        } else {
            messageEl.textContent = data.message;
            bankAmount = data.new_balance;
            updateBank();
            gameOver = true;
            updateBetButtons();
            updateActionButtons();
        }
    } catch (error) {
        console.error('Ошибка при ведении войны:', error);
        messageEl.textContent = 'Произошла ошибка. Попробуйте еще раз.';
        gameOver = true;
        updateBetButtons();
        updateActionButtons();
    }
}

async function surrender() {
    messageEl.textContent = 'Вы сдались. Половина ставки возвращена.';
    updateActionButtons('round_active'); // Отключаем кнопки во время сдачи

    try {
        const response = await fetch('/game/surrender_war/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({ initial_bet_amount: currentBet, game_click_id: gameClickId })
        });
        const data = await response.json();

        if (data.status === 'success') {
            bankAmount = data.new_balance;
            messageEl.textContent = data.message;
            bankAmountEl.textContent = bankAmount.toFixed(2);
            gameOver = true;
            messageEl.classList.add('lose'); // Сдача - это по сути проигрыш части ставки
            updateBetButtons();
            updateActionButtons();
        } else {
            messageEl.textContent = data.message;
            bankAmount = data.new_balance;
            updateBank();
            gameOver = true;
            updateBetButtons();
            updateActionButtons();
        }
    } catch (error) {
        console.error('Ошибка при сдаче:', error);
        messageEl.textContent = 'Произошла ошибка. Попробуйте еще раз.';
        gameOver = true;
        updateBetButtons();
        updateActionButtons();
    }
}

// Обработчики событий
startGameBtn.addEventListener('click', startGame);
goToWarBtn.addEventListener('click', goToWar);
surrenderBtn.addEventListener('click', surrender);
newGameBtn.addEventListener('click', () => {
    if (!gameOver && confirm('Вы уверены, что хотите начать новую игру? Текущая ставка будет потеряна.')) {
        // Если игра не закончена, но пользователь хочет начать новую, возвращаем ставку
        bankAmount += currentBet;
        updateBank();
    }
    resetGame();
});

betButtons.forEach(btn => {
    btn.addEventListener('click', () => {
        const bet = parseFloat(btn.dataset.bet);
        if (gameOver) {
            currentBet = bet;
            updateBetButtons();
            startGameBtn.disabled = false; // Активируем кнопку "Сделать ставку"
            messageEl.textContent = `Ставка: $${currentBet.toFixed(2)}. Нажмите "Сделать ставку", чтобы начать.`;
        } else {
            if (confirm('Изменить ставку? Текущая игра будет завершена.')) {
                bankAmount += currentBet; // Возвращаем старую ставку
                currentBet = bet;
                updateBank();
                resetGame(); // Сбрасываем игру
                startGameBtn.disabled = false; // Активируем кнопку "Сделать ставку"
                messageEl.textContent = `Ставка: $${currentBet.toFixed(2)}. Нажмите "Сделать ставку", чтобы начать.`;
            }
        }
    });
});

exitBtn.addEventListener('click', () => {
    updateBalanceOnServer(bankAmount, 'war');
    window.location.href = "/";
});

// Вспомогательная функция для получения CSRF-токена
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// Функция для обновления баланса на сервере
async function updateBalanceOnServer(newBalance, gameName) {
    try {
        const response = await fetch('/game/update_redirect/', { // Используем update_redirect
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({ balance: newBalance, game_name: gameName })
        });
        const data = await response.json();
        if (data.status === 'success') {
            console.log('Баланс успешно обновлен на сервере:', data.new_balance);
            const headerBalanceElement = document.querySelector('.balance-amount');
            if (headerBalanceElement) {
                headerBalanceElement.innerText = data.new_balance.toLocaleString("en-GB");
            }
        } else {
            console.error('Ошибка при обновлении баланса на сервере:', data.message);
        }
    } catch (error) {
        console.error('Ошибка сети при обновлении баланса:', error);
    }
}

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', () => {
    deck = createDeck();
    shuffleDeck(deck);
    updateBank(); // Обновляем отображение баланса при загрузке
    updateBetButtons();
    updateActionButtons();
});
