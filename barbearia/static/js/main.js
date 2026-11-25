// Main JavaScript for Barbearia Booking & Dashboards

document.addEventListener('DOMContentLoaded', () => {
    // 0. Mobile Navigation Toggle
    const navToggle = document.getElementById('nav_toggle');
    const navLinks = document.getElementById('nav_links');
    if (navToggle && navLinks) {
        navToggle.addEventListener('click', () => {
            const isOpen = navLinks.classList.toggle('open');
            navToggle.setAttribute('aria-expanded', String(isOpen));
        });
    }

    // Auto-dismiss flash alerts after 5s
    document.querySelectorAll('.flash-container .alert').forEach(alert => {
        setTimeout(() => {
            alert.style.opacity = '0';
            alert.style.transform = 'translateY(-8px)';
            alert.style.transition = 'opacity 0.3s ease, transform 0.3s ease';
            setTimeout(() => alert.remove(), 300);
        }, 5000);
    });

    // Password visibility toggles
    document.querySelectorAll('[data-toggle-password]').forEach(btn => {
        btn.addEventListener('click', () => {
            const targetId = btn.getAttribute('data-toggle-password');
            const input = document.getElementById(targetId);
            if (!input) return;
            const isPwd = input.type === 'password';
            input.type = isPwd ? 'text' : 'password';
            const icon = btn.querySelector('i');
            if (icon) {
                icon.classList.toggle('fa-eye', !isPwd);
                icon.classList.toggle('fa-eye-slash', isPwd);
            }
        });
    });

    // Live table search filter
    document.querySelectorAll('[data-table-search]').forEach(input => {
        const tableId = input.getAttribute('data-table-search');
        const table = document.getElementById(tableId);
        if (!table) return;
        const rows = table.querySelectorAll('tbody tr');
        input.addEventListener('input', () => {
            const query = input.value.trim().toLowerCase();
            rows.forEach(row => {
                const text = row.textContent.toLowerCase();
                row.style.display = text.includes(query) ? '' : 'none';
            });
        });
    });

    // 1. Client Booking Dynamic Slot Picker
    const dateInput = document.getElementById('appointment_date');
    const slotsContainer = document.getElementById('booking_slots_container');
    const selectedSlotInput = document.getElementById('selected_time_slot');
    const selectedSlotDisplay = document.getElementById('selected_slot_display');
    const selectedServiceDisplay = document.getElementById('selected_service_display');
    const bookingSubmitBtn = document.getElementById('booking_submit_btn');

    function updateSubmitState() {
        if (!bookingSubmitBtn) return;
        const hasSlot = Boolean(selectedSlotInput && selectedSlotInput.value);
        const hasService = Boolean(document.querySelector('input[name="service_id"]:checked'));
        bookingSubmitBtn.disabled = !(hasSlot && hasService);
    }

    if (dateInput && slotsContainer) {
        dateInput.addEventListener('change', () => {
            loadSlotsForDate(dateInput.value);
        });

        document.querySelectorAll('[data-quick-date]').forEach(btn => {
            btn.addEventListener('click', () => {
                const targetDate = btn.getAttribute('data-quick-date');
                if (targetDate) {
                    dateInput.value = targetDate;
                    loadSlotsForDate(targetDate);
                }
            });
        });

        if (dateInput.value) {
            loadSlotsForDate(dateInput.value);
        }
    }

    function loadSlotsForDate(dateStr) {
        if (!slotsContainer) return;

        slotsContainer.innerHTML = '<div style="grid-column: 1 / -1; text-align: center; color: var(--text-muted); padding: 1.5rem;">Carregando horários disponíveis...</div>';
        if (selectedSlotInput) selectedSlotInput.value = '';
        if (selectedSlotDisplay) selectedSlotDisplay.textContent = 'Nenhum horário selecionado';
        updateSubmitState();

        fetch(`/api/slots?date=${encodeURIComponent(dateStr)}`)
            .then(res => res.json())
            .then(data => {
                slotsContainer.innerHTML = '';
                const slots = data.slots;

                if (!slots || slots.length === 0) {
                    slotsContainer.innerHTML = '<div style="grid-column: 1 / -1; text-align: center; color: var(--text-muted);">Nenhum horário cadastrado para este dia.</div>';
                    return;
                }

                let availableCount = 0;

                slots.forEach(slot => {
                    const btn = document.createElement('button');
                    btn.type = 'button';
                    btn.className = 'slot-btn';
                    btn.dataset.time = slot.time_slot;

                    let statusText = '';
                    if (!slot.is_working) {
                        btn.classList.add('blocked');
                        btn.disabled = true;
                        statusText = 'Folga';
                    } else if (slot.is_booked) {
                        btn.classList.add('booked');
                        btn.disabled = true;
                        statusText = 'Ocupado';
                    } else if (slot.is_past) {
                        btn.classList.add('blocked');
                        btn.disabled = true;
                        statusText = 'Encerrado';
                    } else {
                        btn.classList.add('available');
                        statusText = 'Disponível';
                        availableCount++;

                        btn.addEventListener('click', () => {
                            document.querySelectorAll('.slot-btn.selected').forEach(el => el.classList.remove('selected'));
                            btn.classList.add('selected');
                            if (selectedSlotInput) selectedSlotInput.value = slot.time_slot;
                            if (selectedSlotDisplay) selectedSlotDisplay.textContent = `${slot.time_slot}h`;
                            updateSubmitState();
                        });
                    }

                    btn.innerHTML = `
                        <span style="font-size: 1.1rem;">${slot.time_slot}</span>
                        <span class="slot-status">${statusText}</span>
                    `;

                    slotsContainer.appendChild(btn);
                });

                if (availableCount === 0) {
                    const warn = document.createElement('div');
                    warn.style.gridColumn = '1 / -1';
                    warn.style.textAlign = 'center';
                    warn.style.color = 'var(--danger)';
                    warn.style.padding = '1rem';
                    warn.innerHTML = '<strong>Atenção:</strong> Não há horários disponíveis para agendamento nesta data. Por favor, selecione outro dia.';
                    slotsContainer.appendChild(warn);
                }
            })
            .catch(err => {
                console.error(err);
                slotsContainer.innerHTML = '<div style="grid-column: 1 / -1; color: var(--danger); text-align: center;">Erro ao carregar horários. Tente recarregar a página.</div>';
            });
    }

    // 2. Service Selection Cards
    const serviceRadioCards = document.querySelectorAll('.service-select-card');
    serviceRadioCards.forEach(card => {
        card.addEventListener('click', () => {
            serviceRadioCards.forEach(c => c.classList.remove('selected-card'));
            card.classList.add('selected-card');
            const radio = card.querySelector('input[type="radio"]');
            if (radio) radio.checked = true;
            if (selectedServiceDisplay) {
                const name = card.getAttribute('data-service-name') || '';
                const price = card.getAttribute('data-service-price') || '';
                selectedServiceDisplay.textContent = name ? `${name} (${price})` : 'Selecionado';
            }
            updateSubmitState();
        });
    });

    // 3. Modals helper
    window.openModal = function(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) modal.classList.add('show');
    };

    window.closeModal = function(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) modal.classList.remove('show');
    };

    document.querySelectorAll('.modal-backdrop').forEach(modal => {
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.classList.remove('show');
            }
        });
    });

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            document.querySelectorAll('.modal-backdrop.show').forEach(m => m.classList.remove('show'));
        }
    });
});
