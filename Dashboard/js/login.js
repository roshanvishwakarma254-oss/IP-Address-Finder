const API_URL = "";
const loginForm =
    document.getElementById("loginForm");

const loginMessage =
    document.getElementById("loginMessage");


loginForm.addEventListener(
    "submit",
    async function (event) {

        event.preventDefault();

        const email =
            document.getElementById("email").value.trim();

        const password =
            document.getElementById("password").value;

        loginMessage.textContent =
            "Logging in...";

        loginMessage.className = "";


        try {

            const response = await fetch(
                `${API_URL}/api/login`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        email: email,
                        password: password
                    })
                }
            );


            const data =
                await response.json();


            if (data.success) {

                // Save login state
                sessionStorage.setItem(
                    "isLoggedIn",
                    "true"
                );

                // Open dashboard
                window.location.href =
                    "./dashboard.html";

                return;
            }


            loginMessage.textContent =
                data.message ||
                "Invalid email or password.";

            loginMessage.className =
                "error";

        } catch (error) {

            console.error(
                "Login error:",
                error
            );

            loginMessage.textContent =
                "Unable to connect to server.";

            loginMessage.className =
                "error";
        }

    }
);