// Sign-in / sign-up page: the `login` Alpine component (template in login.html) opens the web UI session
// (cookie set by POST /login), the single sign-in of the catalog, the pages and their sync API calls.
// Accounts are created with POST /users/create, the same account then syncs KoReader / CrossPoint.
(function () {
    'use strict';

    const TEXTS = {
        signIn: {
            title: '{{t:Se connecter}}',
            intro: '{{t:Retrouvez vos suggestions de lecture et vos statistiques. Le même compte synchronise votre progression sur KoReader et CrossPoint.}}',
            submit: '{{t:Se connecter}}',
            question: '{{t:Pas encore de compte ?}}',
            toggle: '{{t:Créer un compte}}',
        },
        signUp: {
            title: '{{t:Créer un compte}}',
            intro: '{{t:Votre compte vous donne des suggestions de lecture et vos statistiques. Utilisez les mêmes identifiants dans KoReader ou CrossPoint pour synchroniser votre progression.}}',
            submit: '{{t:Créer le compte}}',
            question: '{{t:Déjà un compte ?}}',
            toggle: '{{t:Se connecter}}',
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
            if (data && data.code === 2002) return '{{t:Ce nom d\'utilisateur est déjà pris.}}';
            if (data && /disabled/i.test(data.message || '')) return '{{t:La création de comptes est désactivée sur ce serveur.}}';
            return '{{t:Nom d\'utilisateur invalide (lettres, chiffres et . _ @ + - uniquement).}}';
        }
    }

    async function openSession(user, password) {
        try {
            await window.PageKit.fetchJson('/login', 'POST', { username: user, password: password });
            return null;
        } catch (e) {
            if (!e.status) throw e;
            if (e.status === 401) return '{{t:Utilisateur ou mot de passe incorrect.}}';
            return '{{t:Connexion impossible (erreur }}' + e.status + ').';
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
                    if (params.get('error')) this.error = '{{t:Utilisateur ou mot de passe incorrect.}}';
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
                        this.error = '{{t:Les mots de passe ne correspondent pas.}}';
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
                        this.error = '{{t:Serveur injoignable : }}' + error.message;
                    } finally {
                        this.busy = false;
                    }
                },
            };
        });
    });
})();
