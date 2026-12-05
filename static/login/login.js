// Sign-in / sign-up page: the `login` Alpine component (template in login.html) opens the web UI session
// (cookie set by POST /login), the single sign-in of the catalog, the pages and their sync API calls.
// Accounts are created with POST /users/create, the same account then syncs KoReader / CrossPoint.
(function () {
    'use strict';

    const TEXTS = {
        signIn: {
            title: '{{t:sign_in_action}}',
            intro: '{{t:see_reading_suggestions_and_statistics_the_same_account_syncs_yo}}',
            submit: '{{t:sign_in_action}}',
            question: '{{t:no_account_yet}}',
            toggle: '{{t:create_an_account}}',
        },
        signUp: {
            title: '{{t:create_an_account}}',
            intro: '{{t:your_account_provides_reading_suggestions_and_statistics_use_the}}',
            submit: '{{t:create_account}}',
            question: '{{t:already_have_an_account}}',
            toggle: '{{t:sign_in_action}}',
        },
    };

    // Only local paths, never another site
    function safeNext(next) {
        return next && next.charAt(0) === '/' && next.charAt(1) !== '/' && next.charAt(1) !== '\\' ? next : '/opds';
    }

    async function createAccount(user, password) {
        try {
            await window.PageKit.fetchJson('/users/create', 'POST', { username: user, password: window.SyncAccount.md5(password) });
            return null;
        } catch (e) {
            if (!e.status) throw e;
            const data = e.data;
            if (data && data.code === 2002) return '{{t:this_username_is_already_taken}}';
            if (data && /disabled/i.test(data.message || '')) return '{{t:account_registration_is_disabled_on_this_server}}';
            return '{{t:invalid_username_letters_numbers_and_only}}';
        }
    }

    async function openSession(user, password) {
        try {
            await window.PageKit.fetchJson('/login', 'POST', { username: user, password: password });
            return null;
        } catch (e) {
            if (!e.status) throw e;
            if (e.status === 401) return '{{t:incorrect_username_or_password}}';
            return '{{t:unable_to_sign_in_error}}' + e.status + ').';
        }
    }

    document.addEventListener('alpine:init', function () {
        window.Alpine.data('login', function () {
            const params = new URLSearchParams(window.location.search);
            return {
                registrationOpen: false,
                signUp: false,
                busy: false,
                error: '',
                next: safeNext(params.get('next')),

                get text() {
                    return this.signUp ? TEXTS.signUp : TEXTS.signIn;
                },

                init() {
                    // Rewritten by the server (REGISTRATION_DISABLED)
                    this.registrationOpen = document.getElementById('account-section').dataset.registration === 'open';
                    this.signUp = this.registrationOpen && params.get('signup') === '1';
                    if (params.get('error')) this.error = '{{t:incorrect_username_or_password}}';
                    window.PageKit.icons(this);
                },

                toggleMode() {
                    this.signUp = !this.signUp;
                    this.error = '';
                },

                // Fields read on submit (not x-model): browser autofill does not always send input events
                async submit() {
                    const user = this.$refs.user.value.trim().toLowerCase();
                    const password = this.$refs.password.value;
                    if (this.signUp && password !== this.$refs.confirm.value) {
                        this.error = '{{t:passwords_do_not_match}}';
                        return;
                    }
                    this.busy = true;
                    this.error = '';
                    try {
                        const error = (this.signUp && await createAccount(user, password)) || await openSession(user, password);
                        if (error) {
                            this.error = error;
                            return;
                        }
                        window.location.replace(this.next);
                    } catch (error) {
                        this.error = '{{t:server_unreachable}}' + error.message;
                    } finally {
                        this.busy = false;
                    }
                },
            };
        });
    });
})();
