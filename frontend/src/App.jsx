// Builds the GameStore page  
// Frontend does not directly connect to PostgreSQL 
// It asks the Python backend for the games (fetch JSON),
// and then displays the data it receives

// Importing React hooks and CSS:
//  useState lets a component remember information that can change
//  useEffect lets a component run code when it first appears on the page
import { useEffect, useState } from "react";
import "./App.css";

// Returns user interface
function App() {
    // State variables to hold the list of games, 
    // loading status (whether frontend is currently waiting for a response),
    // and error message 
    //
    // useState returns the current value and a function that changes it
    const [games, setGames] = useState([]);
    const [loading, setLoading] = useState(true);  // starts with true because page hasn't loaded its games yet
    const [error, setError] = useState("");


    // Games published by the current publisher
    const [publisherGames, setPublisherGames] = useState([]);
    const [publisherGamesLoading, setPublisherGamesLoading] = useState(false);
    const [publisherGamesError, setPublisherGamesError] = useState("");


    // Authentication state
    // We check whether the browser already has a saved login token
    // If it does, we use it; otherwise, the token starts empty
    const [token, setToken] = useState(
        // sessionStorage is a browser feature that stores information for the current browser tab
        // () => is a function passedas the inital state to useState, so that sessionStorage is only 
        // accessed once when the component first appears 
        () => sessionStorage.getItem("access_token") || ""  
    );

    // This variable stores information about the currently logged-in account
    const [account, setAccount] = useState(null);


    // Wallet state
    const [walletBalance, setWalletBalance] = useState(null);
    const [walletLoading, setWalletLoading] = useState(false);
    const [walletError, setWalletError] = useState("");

    // Personal library state
    const [library, setLibrary] = useState([]);
    const [libraryLoading, setLibraryLoading] = useState(false);
    const [libraryError, setLibraryError] = useState("");

    // Purchase state
    const [purchaseLoading, setPurchaseLoading] = useState({});
    const [purchaseErrors, setPurchaseErrors] = useState({});
    const [purchaseMessages, setPurchaseMessages] = useState({});

    
    // Login and registration form
    // authMode determines whether the user is currently using the login form or registration form
    const [authMode, setAuthMode] = useState("login");

    // This state stores everything the user types into the login or registration form
    const [authForm, setAuthForm] = useState({
        username: "",
        email: "",
        password: ""
    });

    const [authLoading, setAuthLoading] = useState(false);  // whether the frontend is currently waiting for an authentication response from the backend
    const [authError, setAuthError] = useState("");  // error message to display if login or registration fails (in backend)
    const [authMessage, setAuthMessage] = useState("");  // success message to display if login or registration succeeds (in backend)


    // Publishing form
    // This state stores the information a publisher enters when creating a new game
    const [gameForm, setGameForm] = useState({
        title: "",
        release_date: "",
        genre: "",
        developer_name: "",
        price: ""
    });


    // DLC publishing form
    const [dlcForm, setDlcForm] = useState({
        game_id: "",
        title: "",
        release_date: "",
        price: ""
    });

    const [dlcLoading, setDlcLoading] = useState(false);
    const [dlcError, setDlcError] = useState("");
    const [dlcMessage, setDlcMessage] = useState("");

    // Tracks which game cards have their DLC sections expanded
    const [expandedDLCs, setExpandedDLCs] = useState({});


    const [publishLoading, setPublishLoading] = useState(false);
    const [publishError, setPublishError] = useState("");
    const [publishMessage, setPublishMessage] = useState("");


    // Reviews state
    // Stores reviews for each game, using game_id as the key
    const [reviews, setReviews] = useState({});

    // Tracks which games have their review sections expanded
    const [expandedReviews, setExpandedReviews] = useState({});

    // Tracks review loading separately for each game
    const [reviewLoading, setReviewLoading] = useState({});

    // Stores review errors separately for each game
    const [reviewErrors, setReviewErrors] = useState({});

    // Stores successful review submission messages
    const [reviewMessages, setReviewMessages] = useState({});

    // Stores the review form values for each game
    const [reviewForms, setReviewForms] = useState({});

    // Tracks review submission and deletion requests
    const [reviewActionLoading, setReviewActionLoading] = useState({});

    // Stores the ID of the review currently being edited
    const [editingReviewId, setEditingReviewId] = useState(null);

    // Stores the values of the edit review form
    const [editReviewForm, setEditReviewForm] = useState({
        rating: "10",
        review_text: ""
    });


    // This function handles the process of getting games from the backend
    async function loadGames() {
        // Start loading and clear any previous error message
        setLoading(true);
        setError("");

        try {
            // fetch() sends an HTTP request to backend
            // This request reaches backend endpoint localhost:8080/api/games
            const response = await fetch("/api/games");

            // Check response
            if (!response.ok) {
                throw new Error(`Failed to load games (HTTP ${response.status})`);
            }

            // Python backend returns JSON,
            // response.json() reads and parses that JSON into JavaScript values,
            // data becomes an array of objects
            const data = await response.json();

            // Check that the response is an array
            if (!Array.isArray(data)) {
                throw new Error("The API did not return a list of games.");
            }

            // Save the games in React state
            // This will trigger a re-render of the component, displaying the new list of games
            setGames(data);

            // Load reviews for every game in the catalog
            data.forEach(game => {
                loadReviews(game.game_id);
            });

        // Handle errors   
        } catch (err) {
            setError(err.message || "Something went wrong.");
        // Finish loading regardless of success or failure
        } finally {
            setLoading(false);
        }
    }


    // Load only games published by the current publisher
    async function loadPublisherGames(authToken = token) {
        setPublisherGamesLoading(true);
        setPublisherGamesError("");

        try {
            const response = await fetch("/api/publisher/games", {
                headers: {
                    Authorization: `Bearer ${authToken}`
                }
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Could not load your published games."
                );
            }

            setPublisherGames(data);

        } catch (err) {
            setPublisherGamesError(
                err.message || "Could not load your published games."
            );
        } finally {
            setPublisherGamesLoading(false);
        }
    }


    // Load reviews for a specific game from the backend
    async function loadReviews(gameId) {
        setReviewLoading(previous => ({
            ...previous,
            [gameId]: true
        }));

        setReviewErrors(previous => ({
            ...previous,
            [gameId]: ""
        }));

        try {
            // Public endpoint: no authentication required
            const response = await fetch(
                `/api/games/${gameId}/reviews`
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Could not load game reviews."
                );
            }

            // Save review information for this game
            setReviews(previous => ({
                ...previous,
                [gameId]: data
            }));

        } catch (err) {
            setReviewErrors(previous => ({
                ...previous,
                [gameId]: err.message || "Could not load reviews."
            }));

        } finally {
            setReviewLoading(previous => ({
                ...previous,
                [gameId]: false
            }));
        }
    }

    // Load the current user's wallet balance
    async function loadWallet(authToken = token) {
        setWalletLoading(true);
        setWalletError("");

        try {
            const response = await fetch("/api/wallet", {
                headers: {
                    Authorization: `Bearer ${authToken}`
                }
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Could not load wallet balance."
                );
            }

            setWalletBalance(data.balance);

        } catch (err) {
            setWalletError(err.message || "Could not load wallet balance.");
        } finally {
            setWalletLoading(false);
        }
    }

    // Load the current user's game library
    async function loadLibrary(authToken = token) {
        setLibraryLoading(true);
        setLibraryError("");

        try {
            const response = await fetch("/api/library", {
                headers: {
                    Authorization: `Bearer ${authToken}`
                }
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Could not load your library."
                );
            }

            setLibrary(data);

        } catch (err) {
            setLibraryError(err.message || "Could not load your library.");
        } finally {
            setLibraryLoading(false);
        }
    }

    // Purchase a game using the current user's wallet balance
    async function handlePurchase(gameId) {
        const game = games.find(item => item.game_id === gameId);

        if (!game) {
            return;
        }

        // Ask the user to confirm the purchase
        const confirmed = window.confirm(
            `Purchase "${game.title}" for $${Number(game.price).toFixed(2)}?`
        );

        if (!confirmed) {
            return;
        }

        setPurchaseLoading(previous => ({
            ...previous,
            [gameId]: true
        }));

        setPurchaseErrors(previous => ({
            ...previous,
            [gameId]: ""
        }));

        setPurchaseMessages(previous => ({
            ...previous,
            [gameId]: ""
        }));

        try {
            const response = await fetch(
                `/api/library/purchase/${gameId}`,
                {
                    method: "POST",
                    headers: {
                        Authorization: `Bearer ${token}`
                    }
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Could not purchase this game."
                );
            }

            setPurchaseMessages(previous => ({
                ...previous,
                [gameId]: "Game purchased successfully!"
            }));

            // Refresh wallet and library after successful purchase
            await Promise.all([
                loadWallet(token),
                loadLibrary(token)
            ]);

        } catch (err) {
            setPurchaseErrors(previous => ({
                ...previous,
                [gameId]: err.message || "Purchase failed."
            }));
        } finally {
            setPurchaseLoading(previous => ({
                ...previous,
                [gameId]: false
            }));
        }
    }


    // Update the review form for a specific game
    function handleReviewChange(gameId, event) {
        const { name, value } = event.target;

        setReviewForms(previous => ({
            ...previous,
            [gameId]: {
                rating: previous[gameId]?.rating ?? "10",
                review_text: previous[gameId]?.review_text ?? "",
                [name]: value
            }
        }));
    }

    // Submit a new review to the backend
    async function handleReviewSubmit(event, gameId) {
        event.preventDefault();

        const form = reviewForms[gameId] || {
            rating: "10",
            review_text: ""
        };

        const rating = Number(form.rating);

        // Validate the rating
        if (!Number.isInteger(rating) || rating < 1 || rating > 10) {
            setReviewErrors(previous => ({
                ...previous,
                [gameId]: "Rating must be between 1 and 10."
            }));
            return;
        }

        setReviewActionLoading(previous => ({
            ...previous,
            [gameId]: true
        }));

        setReviewErrors(previous => ({
            ...previous,
            [gameId]: ""
        }));

        setReviewMessages(previous => ({
            ...previous,
            [gameId]: ""
        }));

        try {
            const response = await fetch(
                `/api/games/${gameId}/reviews`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        Authorization: `Bearer ${token}`
                    },
                    body: JSON.stringify({
                        rating: rating,
                        review_text: form.review_text.trim() || null
                    })
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Could not submit review."
                );
            }

            // Display a success message
            setReviewMessages(previous => ({
                ...previous,
                [gameId]: "Your review was successfully submitted!"
            }));

            // Clear the review form
            setReviewForms(previous => ({
                ...previous,
                [gameId]: {
                    rating: "10",
                    review_text: ""
                }
            }));

            // Reload reviews to display the new review and updated average
            await loadReviews(gameId);

        } catch (err) {
            setReviewErrors(previous => ({
                ...previous,
                [gameId]: err.message || "Could not submit review."
            }));
        } finally {
            setReviewActionLoading(previous => ({
                ...previous,
                [gameId]: false
            }));
        }
    }

    // Start editing an existing review
    function startEditingReview(review) {
        setEditingReviewId(review.review_id);

        setEditReviewForm({
            rating: String(review.rating ?? 10),
            review_text: review.review_text || ""
        });
    }

    // Update the edit review form
    function handleEditReviewChange(event) {
        const { name, value } = event.target;

        setEditReviewForm(previous => ({
            ...previous,
            [name]: value
        }));
    }

    // Submit changes to an existing review
    async function handleEditReviewSubmit(event, gameId, reviewId) {
        event.preventDefault();

        const rating = Number(editReviewForm.rating);

        if (!Number.isInteger(rating) || rating < 1 || rating > 10) {
            setReviewErrors(previous => ({
                ...previous,
                [gameId]: "Rating must be between 1 and 10."
            }));
            return;
        }

        setReviewActionLoading(previous => ({
            ...previous,
            [gameId]: true
        }));

        setReviewErrors(previous => ({
            ...previous,
            [gameId]: ""
        }));

        try {
            const response = await fetch(
                `/api/reviews/${reviewId}`,
                {
                    method: "PUT",
                    headers: {
                        "Content-Type": "application/json",
                        Authorization: `Bearer ${token}`
                    },
                    body: JSON.stringify({
                        rating: rating,
                        review_text: editReviewForm.review_text.trim() || null
                    })
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || "Could not update review.");
            }

            setReviewMessages(previous => ({
                ...previous,
                [gameId]: "Review updated successfully!"
            }));

            setEditingReviewId(null);

            await loadReviews(gameId);

        } catch (err) {
            setReviewErrors(previous => ({
                ...previous,
                [gameId]: err.message || "Could not update review."
            }));
        } finally {
            setReviewActionLoading(previous => ({
                ...previous,
                [gameId]: false
            }));
        }
    }

    // Delete an existing review
    async function handleDeleteReview(reviewId, gameId) {

        // Ask for confirmation before deleting
        if (!window.confirm("Are you sure you want to delete this review?")) {
            return;
        }

        setReviewActionLoading(previous => ({
            ...previous,
            [gameId]: true
        }));

        setReviewErrors(previous => ({
            ...previous,
            [gameId]: ""
        }));

        try {
            const response = await fetch(
                `/api/reviews/${reviewId}`,
                {
                    method: "DELETE",
                    headers: {
                        Authorization: `Bearer ${token}`
                    }
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || "Could not delete review.");
            }

            setReviewMessages(previous => ({
                ...previous,
                [gameId]: "Review deleted successfully."
            }));

            setEditingReviewId(null);

            await loadReviews(gameId);

        } catch (err) {
            setReviewErrors(previous => ({
                ...previous,
                [gameId]: err.message || "Could not delete review."
            }));
        } finally {
            setReviewActionLoading(previous => ({
                ...previous,
                [gameId]: false
            }));
        }
    }


    // Check whether the browser already has a valid login token
    async function restoreSession() {
        // Retrieve the saved token from sessionStorage (with setItem in handleAuthSubmit)
        const savedToken = sessionStorage.getItem("access_token");

        // If there is no saved token, the user has never logged in, so we return early
        if (!savedToken) {
            return;
        }

        // Start the request to the backend to check whether the saved token is valid
        try {
            // Send an HTTP request to the backend endpoint /api/me via fetch(), 
            // which returns information about the currently logged-in account
            //
            // The await keyword tells JavaScript to wait for the HTTP response from backend
            // before continuing with the next instruction in this function
            const response = await fetch("/api/me", {
                // HTTP headers contain additional information about a request
                headers: {
                    Authorization: `Bearer ${savedToken}`
                }
            });

            // Check whether the HTTP response was successful
            if (!response.ok) {
                throw new Error("Invalid login session.");
            }

            // The backend returns the account information as JSON
            // response.json() reads the response body and converts the JSON into a JavaScript object in data
            const data = await response.json(); 

            // Restore/update 2 React state variables (so that the component displays the correct information)
            setToken(savedToken);  // restores the login token
            setAccount(data);  // restores account information (username and role)

            // Load wallet and library for regular users
            if (data.role === "user") {
                await Promise.all([
                    loadWallet(savedToken),
                    loadLibrary(savedToken)
                ]);
            } else if (data.role === "publisher") {
                await loadPublisherGames(savedToken);
            }

        // Token is invalid or expired, or backend cannot be reached
        } catch (err) {
            sessionStorage.removeItem("access_token");
            setToken("");
            setAccount(null);
        }
    }
    
    // Update the login or registration form when the user types
    // The event parameter represents an event generated by the browser
    // React passes that event to our function
    function handleAuthChange(event) {
        const { name, value } = event.target;  // extract the input info (object destructuring)

        // Update the authForm state variable with the new value
        setAuthForm(previous => ({
            ...previous,  // represents the prev state of the form, preserving the other fields (username, email, password) that haven't changed

            // A computed property name: this allows JavaScript to decide 
            // which property to update based on the value of name (username, email, or password)
            [name]: value  
        }));
    }

    // Register a new account or log in to an existing account
    async function handleAuthSubmit(event) {
        // Prevent the browser from reloading the page when the form is submitted (default behavior)
        event.preventDefault();  

        // Prepare and validate the authentication form data
        const username = authForm.username.trim();
        const email = authForm.email.trim();
        const password = authForm.password;

        // Username validation
        if (!username || username.length > 32) {
            setAuthError("Username must contain 1–32 characters.");
            return;
        }

        // Email and password validation during registration
        if (authMode === "register") {

            if (!email || email.length > 254) {
                setAuthError("Email must contain no more than 254 characters.");
                return;
            }

            // Basic email format check
            const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

            if (!emailPattern.test(email)) {
                setAuthError("Please enter a valid email address.");
                return;
            }

            if (password.length < 8 || password.length > 128) {
                setAuthError("Password must contain 8–128 characters.");
                return;
            }

        } else {
            // Login allows previously created passwords shorter than 8 characters
            if (!password || password.length > 128) {
                setAuthError("Password must contain 1–128 characters.");
                return;
            }
        }

        // Set loading and clear previous messages
        setAuthLoading(true);
        setAuthError("");
        setAuthMessage("");

        try {
            // Using let bcs the value of response will be different depending on whether the user is registering or logging in
            let response; 

            // Registration endpoint in backend expects JSON
            if (authMode === "register") {

                // Send registration data as JSON
                // fetch() sends an HTTP request to the backend endpoint /api/register
                response = await fetch("/api/register", {
                    method: "POST",  // tells the backend that we want to submit data
                    headers: {
                        "Content-Type": "application/json"  // tells FastAPI that the request body contains JSON data
                    },
                    // JSON.stringify() converts a JavaScript object into a JSON string
                    body: JSON.stringify({
                        username: username,
                        email: email,
                        password: password
                    })
                });

                const data = await response.json();  // read the response

                // data.detail contains the error message returned by the backend if registration fails
                if (!response.ok) {
                    throw new Error(data.detail || "Registration failed.");
                }

                setAuthMessage("Account created! You can now log in.");
                
                // Switch to login form after successful registration
                // The user must log in separately using their new account after registration
                setAuthMode("login");  

                // Clear the password field after successful registration
                setAuthForm(previous => ({
                    ...previous,  // preserves the username and email fields
                    password: ""
                }));

            // Login endpoint in backend expects form-encoded data
            } else {

                // Login endpoint expects form-encoded data
                // Create form data in the format username=player1&password=myPassword123
                const formData = new URLSearchParams();

                // Add the username and password to the form data
                formData.append("username", username);
                formData.append("password", password);

                // Send the login HTTP request to the backend
                response = await fetch("/api/login", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/x-www-form-urlencoded"  // tells FastAPI that the data is form-encoded
                    },
                    body: formData
                });

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(data.detail || "Login failed.");
                }

                // Save the JWT login token in the current browser tab
                sessionStorage.setItem("access_token", data.access_token);

                setToken(data.access_token);  // update the React token state

                // Save account information in React state
                setAccount({
                    username: data.username,
                    role: data.role
                });

                // Load wallet and library after login
                if (data.role === "user") {
                    await Promise.all([
                        loadWallet(data.access_token),
                        loadLibrary(data.access_token)
                    ]);
                } else if (data.role === "publisher") {
                    await loadPublisherGames(data.access_token);
                }

                // Clear the login form after successful login
                setAuthForm({
                    username: "",
                    email: "",
                    password: ""
                });
            }

        // Possible errors include:
        //  incorrect password,
        //  username already exists (during registration),
        //  backend is unreachable
        //  unexpected response from backend
        } catch (err) {
            setAuthError(err.message || "Something went wrong.");
        } finally {  // always finish the loading state regardless of success or failure
            setAuthLoading(false);
        }
    }

    // Log out the current account
    function logout() {
        sessionStorage.removeItem("access_token");  // remove the saved token

        setToken("");  // clear the React token state
        setAccount(null);  // remove the account information from React state


        // Clear wallet and library information
        // This prevents information from the previous account remaining visible after logout
        setWalletBalance(null);
        setLibrary([]);
        setWalletError("");
        setLibraryError("");
        setPurchaseErrors({});
        setPurchaseMessages({});

        setPublisherGames([]);
        setPublisherGamesError("");

        setAuthMode("login");  // return to login mode

        // Clear the login form
        setAuthForm({
            username: "",
            email: "",
            password: ""
        });

        // Clear prev messages and errors
        setPublishError("");
        setPublishMessage("");
        setAuthError("");
        setAuthMessage("");
    }

    // Update the React state whenever the publisher changes something in the publishing form
    function handleGameChange(event) {
        const { name, value } = event.target;  // extract the input info

        // Update the gameForm state variable with the new value
        setGameForm(previous => ({
            ...previous,  // preserves the other fields (title, release_date, genre, price) that haven't changed
            [name]: value
        }));
    }

    // Send a new game to the backend (publishing a game)
    async function handlePublishSubmit(event) {
        event.preventDefault();  // prevent the default form submission behavior (page reload)


        // Prepare and validate game data
        const title = gameForm.title.trim();
        const genre = gameForm.genre.trim();
        const developerName = gameForm.developer_name.trim();
        const priceText = gameForm.price.trim();

        if (!title || title.length > 100) {
            setPublishError("Game title must contain 1–100 characters.");
            return;
        }

        if (!genre || genre.length > 50) {
            setPublishError("Genre must contain 1–50 characters.");
            return;
        }

        if (developerName.length > 100) {
            setPublishError("Developer name must contain 1–100 characters.");
            return;
        }

        if (!gameForm.release_date) {
            setPublishError("Please select a release date.");
            return;
        }

        // Price must be non-negative and contain at most two decimal places
        if (!/^\d+(\.\d{1,2})?$/.test(priceText)) {
            setPublishError("Price must have no more than 2 decimal places.");
            return;
        }


        const price = Number(priceText);

        if (
            !Number.isFinite(price) ||
            price < 0 ||
            price > 99999999.99
        ) {
            setPublishError("Price must be between 0 and 99999999.99.");
            return;
        }

        // Prepare the loading and message states
        setPublishLoading(true);
        setPublishError("");
        setPublishMessage("");

        try {
            // Send the HTTP request to the backend endpoint /api/games (def publish_game()) 
            // to publish a new game
            const response = await fetch("/api/games", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",

                    // FastAPI:
                    // 1. OAuth2PasswordBearer extracts the token
                    // 2. get_current_account() verifies the token
                    // 3. require_publisher() checks the account's actual role in PostgreSQL
                    // 4. Only then can the publishing endpoint execute
                    Authorization: `Bearer ${token}`  
                },
                body: JSON.stringify({
                    title: title,
                    release_date: gameForm.release_date,
                    genre: genre,
                    developer_name: developerName || null,
                    price: price
                })
            });

            const data = await response.json();

            // respone.ok tells us whether the HTTP status code indicates success (200–299)
            if (!response.ok) {
                throw new Error(data.detail || "Could not publish game.");
            }

            // Display a successful publishing message
            // Update the React state setPublishMessage
            setPublishMessage(
                `"${data.title}" was successfully published!`
            );

            // Clear the form
            setGameForm({
                title: "",
                release_date: "",
                genre: "",
                developer_name: "",
                price: ""
            });

            // Reload the catalog to display the new game
            await Promise.all([
                loadGames(),
                loadPublisherGames(token)
            ]);

        } catch (err) {
            setPublishError(err.message || "Something went wrong.");
        } finally {
            setPublishLoading(false);
        }
    }

    // Update the DLC form when the publisher types
    function handleDlcChange(event) {
        const { name, value } = event.target;

        setDlcForm(previous => ({
            ...previous,
            [name]: value
        }));
    }


    // Submit a new DLC to the backend
    async function handleDlcSubmit(event) {
        event.preventDefault();

        const gameId = Number(dlcForm.game_id);
        const title = dlcForm.title.trim();
        const priceText = dlcForm.price.trim();

        if (!gameId) {
            setDlcError("Please select a game.");
            return;
        }

        if (!title || title.length > 100) {
            setDlcError("DLC title must contain 1–100 characters.");
            return;
        }

        if (!dlcForm.release_date) {
            setDlcError("Please select a release date.");
            return;
        }

        if (!/^\d+(\.\d{1,2})?$/.test(priceText)) {
            setDlcError("Price must have no more than 2 decimal places.");
            return;
        }

        const price = Number(priceText);

        if (
            !Number.isFinite(price) ||
            price < 0 ||
            price > 99999999.99
        ) {
            setDlcError("Price must be between 0 and 99999999.99.");
            return;
        }

        setDlcLoading(true);
        setDlcError("");
        setDlcMessage("");

        try {
            const response = await fetch(
                `/api/games/${gameId}/dlcs`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        Authorization: `Bearer ${token}`
                    },
                    body: JSON.stringify({
                        title: title,
                        release_date: dlcForm.release_date,
                        price: price
                    })
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Could not create DLC."
                );
            }

            setDlcMessage(`"${data.title}" was successfully created!`);

            setDlcForm(previous => ({
                ...previous,
                title: "",
                release_date: "",
                price: ""
            }));

            // Reload games so the new DLC appears in the catalog
            await loadGames();

        } catch (err) {
            setDlcError(err.message || "Something went wrong.");
        } finally {
            setDlcLoading(false);
        }
    }


    // This tells React to call loadGames() when the component App first appears on the page
    // To not have to click the "Refresh games" button to load the games on the first visit
    useEffect(() => {
        loadGames();
        restoreSession();
    }, []);

    // Building the page
    return (
        <main className="store">
            {/* Header section with title */}
            <header className="store-header">
                <div>
                    <p className="eyebrow">Games</p>
                    <h1>GameStore</h1>
                    <p className="subtitle">
                        Games table
                    </p>
                </div>

                {account ? (
                    <div className="account-summary">
                        <div>
                            <strong>{account.username}</strong>
                            <span>{account.role}</span>
                        </div>

                        {/* Refresh button */}
                        <button
                            className="refresh-button"
                            onClick={logout}
                        >
                            Log out
                        </button>
                    </div>
                ) : (
                    <span>Browsing as guest</span>
                )}
            </header>

            {/* Display wallet balance only for regular users (not publishers) */}
            {account?.role === "user" && (
                <div className="wallet-balance">
                    <h3>Wallet</h3>

                    {walletLoading ? (
                        <p>Loading balance...</p>
                    ) : walletError ? (
                        <p className="error">{walletError}</p>
                    ) : (
                        <p>
                            Balance:{" "}
                            {walletBalance !== null
                                ? `$${Number(walletBalance).toFixed(2)}`
                                : "—"}
                        </p>
                    )}
                </div>
            )}

            {/* My Library section: only displayed for regular users */}
            {account?.role === "user" && (
                <section className="library-section">
                    <h2>My Library</h2>

                    {libraryLoading ? (
                        <p>Loading your library...</p>
                    ) : libraryError ? (
                        <p className="error">{libraryError}</p>
                    ) : library.length === 0 ? (
                        <p>You haven't purchased any games yet.</p>
                    ) : (
                        <div className="library-grid">
                            {library.map((item) => (
                                <article className="library-card" key={item.game_id}>
                                    <h3>{item.title}</h3>

                                    <p>Genre: {item.genre || "Unknown"}</p>

                                    <p>
                                        Purchased:{" "}
                                        {item.purchase_date
                                            ? new Date(
                                                `${item.purchase_date}T00:00:00`
                                            ).toLocaleDateString()
                                            : "Unknown"}
                                    </p>

                                    <p>
                                        Playtime: {item.playtime_hours ?? 0} hours
                                    </p>
                                </article>
                            ))}
                        </div>
                    )}
                </section>
            )}

            {/* Catalog section with the list of games */}
            <section className="catalog">

                {/* Login and registration section */}
                {!account && (
                    <section className="section-panel">

                        <h2>
                            {authMode === "login"
                                ? "Welcome back"
                                : "Create an account"}
                        </h2>

                        {/* Switch between login and registration */}
                        <div className="auth-tabs">

                            {/* Login button */}
                            <button
                                type="button"
                                onClick={() => {
                                    setAuthMode("login");
                                    setAuthError("");
                                    setAuthMessage("");
                                }}
                            >
                                Log in
                            </button>

                            {/* Registration button */}
                            <button
                                type="button"
                                onClick={() => {
                                    setAuthMode("register");
                                    setAuthError("");
                                    setAuthMessage("");
                                }}
                            >
                                Register
                            </button>

                        </div>

                        <form onSubmit={handleAuthSubmit}>

                            {/* Username */}
                            <label>
                                Username
                                <input
                                    type="text"
                                    name="username"
                                    value={authForm.username}
                                    onChange={handleAuthChange}
                                    maxLength={32}
                                    required
                                />
                            </label>

                            {/* Email is only needed during registration */}
                            {authMode === "register" && (
                                <label>
                                    Email
                                    <input
                                        type="email"
                                        name="email"
                                        value={authForm.email}
                                        onChange={handleAuthChange}
                                        maxLength={254}
                                        required
                                    />
                                </label>
                            )}

                            {/* Password */}
                            <label>
                                Password
                                <input
                                    type="password"
                                    name="password"
                                    value={authForm.password}
                                    onChange={handleAuthChange}
                                    minLength={authMode === "register" ? 8 : 1}
                                    maxLength={128}
                                    required
                                />
                            </label>

                            {/* Error and success messages */}
                            {authError && (
                                <p className="error-message">{authError}</p>
                            )}

                            {authMessage && (
                                <p className="success-message">{authMessage}</p>
                            )}

                            <button
                                type="submit"
                                disabled={authLoading}
                            >
                                {authLoading
                                    ? "Please wait..."
                                    : authMode === "login"
                                        ? "Log in"
                                        : "Create account"}
                            </button>

                        </form>

                    </section>
                )}

                {/* Information for logged-in accounts */}
                {account && (
                    <section className="section-panel">

                        <h2>Hello, {account.username}!</h2>

                        {account.role === "publisher" ? (
                            <p>
                                You are logged in as a publisher.
                                You can publish games below.
                            </p>
                        ) : (
                            <p>
                                You are logged in as a user.
                                You can browse the game catalog.
                            </p>
                        )}

                    </section>
                )}

                {/* Publishing form: only displayed to publishers */}
                {account?.role === "publisher" && (
                    <section className="section-panel">

                        <h2>Publish a game</h2>

                        <p>Add a new game to the GameStore catalog.</p>

                        <form onSubmit={handlePublishSubmit}>

                            <label>
                                Game title
                                <input
                                    type="text"
                                    name="title"
                                    value={gameForm.title}
                                    onChange={handleGameChange}
                                    minLength={1}
                                    maxLength="100"
                                    required
                                />
                            </label>

                            <label>
                                Release date
                                <input
                                    type="date"
                                    name="release_date"
                                    value={gameForm.release_date}
                                    onChange={handleGameChange}
                                    required
                                />
                            </label>

                            <label>
                                Genre
                                <input
                                    type="text"
                                    name="genre"
                                    value={gameForm.genre}
                                    onChange={handleGameChange}
                                    minLength={1}
                                    maxLength="50"
                                    required
                                />
                            </label>

                            <label>
                                Developer name (optional)
                                <input
                                    type="text"
                                    name="developer_name"
                                    value={gameForm.developer_name}
                                    onChange={handleGameChange}
                                    maxLength="100"
                                />
                            </label>

                            <label>
                                Price (USD)
                                <input
                                    type="number"
                                    name="price"
                                    value={gameForm.price}
                                    onChange={handleGameChange}
                                    min="0"
                                    max={99999999.99}
                                    step="0.01"
                                    required
                                />
                            </label>

                            {publishError && (
                                <p className="error-message">{publishError}</p>
                            )}

                            {publishMessage && (
                                <p className="success-message">{publishMessage}</p>
                            )}

                            <button
                                type="submit"
                                disabled={publishLoading}
                            >
                                {publishLoading ? "Publishing..." : "Publish game"}
                            </button>

                        </form>
                    </section>     
                )}

                {/* DLC publishing form: only displayed to publishers */}
                {account?.role === "publisher" && (
                    <section className="section-panel">

                        <h2>Publish a DLC</h2>

                        <p>Add downloadable content to one of your published games.</p>

                        <form onSubmit={handleDlcSubmit}>

                            <label>
                                Game
                                <select
                                    name="game_id"
                                    value={dlcForm.game_id}
                                    onChange={handleDlcChange}
                                    disabled={publisherGamesLoading || publisherGames.length === 0}
                                    required
                                >
                                    <option value="">
                                        {publisherGamesLoading
                                            ? "Loading your games..."
                                            : "Select your game"}
                                    </option>

                                    {publisherGames.map(game => (
                                        <option
                                            key={game.game_id}
                                            value={game.game_id}
                                        >
                                            {game.title}
                                        </option>
                                    ))}
                                </select>

                                {publisherGamesError && (
                                    <p className="error-message">{publisherGamesError}</p>
                                )}

                                {!publisherGamesLoading &&
                                    !publisherGamesError &&
                                    publisherGames.length === 0 && (
                                        <p>You haven't published any games yet.</p>
                                    )}

                            </label>

                            <label>
                                DLC title
                                <input
                                    type="text"
                                    name="title"
                                    value={dlcForm.title}
                                    onChange={handleDlcChange}
                                    maxLength={100}
                                    required
                                />
                            </label>

                            <label>
                                Release date
                                <input
                                    type="date"
                                    name="release_date"
                                    value={dlcForm.release_date}
                                    onChange={handleDlcChange}
                                    required
                                />
                            </label>

                            <label>
                                Price (USD)
                                <input
                                    type="number"
                                    name="price"
                                    value={dlcForm.price}
                                    onChange={handleDlcChange}
                                    min="0"
                                    max={99999999.99}
                                    step="0.01"
                                    required
                                />
                            </label>

                            {dlcError && (
                                <p className="error-message">{dlcError}</p>
                            )}

                            {dlcMessage && (
                                <p className="success-message">{dlcMessage}</p>
                            )}

                            <button
                                type="submit"
                                disabled={dlcLoading || publisherGames.length === 0}
                            >
                                {dlcLoading ? "Publishing..." : "Publish DLC"}
                            </button>

                        </form>

                    </section>
                )}


                <div className="catalog-heading">
                    <h2>Game catalog</h2>
                    {!loading && !error && (
                        <span>{games.length} games</span>
                    )}
                </div>

                {/* Show loading message while waiting for the backend response */}
                {loading && (
                    <p className="status-message">Loading games...</p>
                )}

                {/* Show error message if there was a problem loading the games */}
                {!loading && error && (
                    <div className="error-message">
                        <p>Could not load the game catalog.</p>
                        <p>{error}</p>
                        <button onClick={loadGames}>Try again</button>
                    </div>
                )}

                {/* Show a message if no games are found */}
                {!loading && !error && games.length === 0 && (
                    <p className="status-message">
                        No games found. Add some games to the games database first.
                    </p>
                )}

                {/* Show the game cards if they were successfully loaded */}
                {!loading && !error && games.length > 0 && (
                    <div className="game-grid">
                        {games.map((game) => (
                            <article
                                className="game-card"
                                key={game.game_id}
                            >
                                {/* Game info details: photo preview, genre, title, release date, and price */}
                                <div className="game-art">
                                    <span>🎮</span>
                                </div>

                                <div className="game-info">
                                    <p className="game-genre">
                                        {game.genre || "Uncategorized"}
                                    </p>

                                    <h3>{game.title}</h3>

                                    {/* Developer and publisher information */}
                                    <p className="game-developer">
                                        <strong>Developer:</strong>{" "}
                                        {game.developers?.length
                                            ? game.developers.join(", ")
                                            : "Unknown"}
                                    </p>

                                    <p className="game-publisher">
                                        <strong>Publisher:</strong>{" "}
                                        {game.publishers?.length
                                            ? game.publishers.join(", ")
                                            : "Unknown"}
                                    </p>

                                    <p className="game-date">
                                        {game.release_date
                                            ? `Released ${game.release_date}`
                                            : "Release date unavailable"}
                                    </p>

                                    <p className="game-price">
                                        {game.price == null
                                            ? "Price unavailable"
                                            : Number(game.price).toLocaleString(
                                                "en-US",
                                                {
                                                    style: "currency",
                                                    currency: "USD"
                                                }
                                            )}
                                    </p>

                                    {/* Buy button */}
                                    {/* This handles three cases: owned games show Owned, 
                                        games without a price cannot be purchased, 
                                        and other games show a Buy button. 
                                        The button also prevents repeated clicks while a purchase is in progress. */}
                                    {account?.role === "user" && (
                                        <div className="purchase-actions">
                                            {library.some((item) => item.game_id === game.game_id) ? (
                                                <p className="owned-label">Owned</p>
                                            ) : game.price == null ? (
                                                <button type="button" disabled>
                                                    Not available for purchase
                                                </button>
                                            ) : (
                                                <>
                                                    <button
                                                        type="button"
                                                        onClick={() => handlePurchase(game.game_id)}
                                                        disabled={!!purchaseLoading[game.game_id]}
                                                    >
                                                        {purchaseLoading[game.game_id]
                                                            ? "Purchasing..."
                                                            : `Buy for $${Number(game.price).toFixed(2)}`}
                                                    </button>

                                                    {purchaseErrors[game.game_id] && (
                                                        <p className="error">{purchaseErrors[game.game_id]}</p>
                                                    )}

                                                    {purchaseMessages[game.game_id] && (
                                                        <p className="success">{purchaseMessages[game.game_id]}</p>
                                                    )}
                                                </>
                                            )}
                                        </div>
                                    )}

                                    {/* Expandable DLC list */}
                                    <button
                                        type="button"
                                        className="dlcs-toggle-button"
                                        aria-expanded={Boolean(expandedDLCs[game.game_id])}
                                        aria-controls={`dlcs-${game.game_id}`}
                                        onClick={() => {
                                            setExpandedDLCs(previous => ({
                                                ...previous,
                                                [game.game_id]: !previous[game.game_id]
                                            }));
                                        }}
                                    >
                                        <span>
                                            Downloadable content ({game.dlcs?.length ?? 0})
                                        </span>

                                        <span
                                            className={`reviews-arrow ${expandedDLCs[game.game_id] ? "is-open" : ""
                                                }`}
                                            aria-hidden="true"
                                        >
                                            ⌄
                                        </span>
                                    </button>

                                    {expandedDLCs[game.game_id] && (
                                        <section
                                            className="dlcs-section"
                                            id={`dlcs-${game.game_id}`}
                                        >
                                            {!game.dlcs || game.dlcs.length === 0 ? (
                                                <p>No DLCs available for this game.</p>
                                            ) : (
                                                <div className="dlc-list">

                                                    {game.dlcs.map(dlc => (
                                                        <article
                                                            className="dlc-item"
                                                            key={dlc.dlc_id}
                                                        >
                                                            <h4>{dlc.title}</h4>

                                                            <p>
                                                                Release date:{" "}
                                                                {dlc.release_date
                                                                    ? new Date(
                                                                        `${dlc.release_date}T00:00:00`
                                                                    ).toLocaleDateString()
                                                                    : "Unknown"}
                                                            </p>

                                                            <p>
                                                                Price:{" "}
                                                                {dlc.price == null
                                                                    ? "Unavailable"
                                                                    : `$${Number(dlc.price).toFixed(2)}`}
                                                            </p>
                                                        </article>
                                                    ))}

                                                </div>
                                            )}
                                        </section>
                                    )}

                                    {/* Button for opening and closing reviews */}
                                    <button
                                        type="button"
                                        className="reviews-toggle-button"
                                        aria-expanded={Boolean(expandedReviews[game.game_id])}
                                        aria-controls={`reviews-${game.game_id}`}
                                        onClick={() => {
                                            setExpandedReviews(previous => ({
                                                ...previous,
                                                [game.game_id]: !previous[game.game_id]
                                            }));
                                        }}
                                    >
                                        <span>
                                            Player reviews
                                            {reviews[game.game_id] &&
                                                ` (${reviews[game.game_id].review_count})`}
                                        </span>

                                        <span
                                            className={`reviews-arrow ${expandedReviews[game.game_id] ? "is-open" : ""
                                                }`}
                                            aria-hidden="true"
                                        >
                                            ⌄
                                        </span>
                                    </button>

                                    {/* Reviews section (displayed when expanded) */}
                                    {expandedReviews[game.game_id] && (
                                        <section
                                            className="reviews-section"
                                            id={`reviews-${game.game_id}`}
                                        >

                                        {reviewLoading[game.game_id] && (
                                            <p className="status-message">
                                                Loading reviews...
                                            </p>
                                        )}

                                        {reviewErrors[game.game_id] && (
                                            <p className="error-message">
                                                {reviewErrors[game.game_id]}
                                            </p>
                                        )}

                                        {reviewMessages[game.game_id] && (
                                            <p className="success-message">
                                                {reviewMessages[game.game_id]}
                                            </p>
                                        )}

                                        {/* Average rating and review count */}
                                        {reviews[game.game_id] && (
                                            <>
                                                <p className="review-summary">
                                                    Average rating:{" "}
                                                    <strong>
                                                        {reviews[game.game_id].average_rating == null
                                                            ? "No ratings yet"
                                                            : `${Number(
                                                                reviews[game.game_id].average_rating
                                                            ).toFixed(1)} / 10`}
                                                    </strong>
                                                </p>

                                                <p className="review-count">
                                                    {reviews[game.game_id].review_count} reviews
                                                </p>

                                                {/* Display existing reviews */}
                                                {reviews[game.game_id].reviews.length === 0 ? (
                                                    <p>No reviews yet.</p>
                                                ) : (
                                                        <div className="review-list">
                                                            {reviews[game.game_id].reviews.map(review => {

                                                                const isOwnReview =
                                                                    account &&
                                                                    account.role === "user" &&
                                                                    review.username === account.username;

                                                                const isEditing =
                                                                    editingReviewId === review.review_id;

                                                                return (
                                                                    <article
                                                                        className="review-item"
                                                                        key={review.review_id}
                                                                    >
                                                                        {isEditing ? (

                                                                            /* Edit review form */
                                                                            <form
                                                                                className="review-form"
                                                                                onSubmit={event =>
                                                                                    handleEditReviewSubmit(
                                                                                        event,
                                                                                        game.game_id,
                                                                                        review.review_id
                                                                                    )
                                                                                }
                                                                            >
                                                                                <h5>Edit your review</h5>

                                                                                <label>
                                                                                    Rating

                                                                                    <select
                                                                                        name="rating"
                                                                                        value={editReviewForm.rating}
                                                                                        onChange={handleEditReviewChange}
                                                                                    >
                                                                                        {[10, 9, 8, 7, 6, 5, 4, 3, 2, 1].map(rating => (
                                                                                            <option key={rating} value={rating}>
                                                                                                {rating} / 10
                                                                                            </option>
                                                                                        ))}
                                                                                    </select>
                                                                                </label>

                                                                                <label>
                                                                                    Your review

                                                                                    <textarea
                                                                                        name="review_text"
                                                                                        value={editReviewForm.review_text}
                                                                                        onChange={handleEditReviewChange}
                                                                                        maxLength={5000}
                                                                                    />
                                                                                </label>

                                                                                <div className="review-actions">

                                                                                    <button
                                                                                        type="submit"
                                                                                        disabled={reviewActionLoading[game.game_id]}
                                                                                    >
                                                                                        Save changes
                                                                                    </button>

                                                                                    <button
                                                                                        type="button"
                                                                                        className="review-cancel-button"
                                                                                        onClick={() => setEditingReviewId(null)}
                                                                                    >
                                                                                        Cancel
                                                                                    </button>

                                                                                </div>
                                                                            </form>

                                                                        ) : (

                                                                            <>
                                                                                <p>
                                                                                    <strong>{review.username || "Former user"}</strong>
                                                                                    {" · "}
                                                                                    <strong>{review.rating}/10</strong>
                                                                                </p>

                                                                                <p>
                                                                                    {review.review_text || "No written comment."}
                                                                                </p>

                                                                                <p className="review-date">
                                                                                    {review.review_date}
                                                                                </p>

                                                                                {/* Only the author can manage their review */}
                                                                                {isOwnReview && (
                                                                                    <div className="review-actions">

                                                                                        <button
                                                                                            type="button"
                                                                                            onClick={() => startEditingReview(review)}
                                                                                            disabled={reviewActionLoading[game.game_id]}
                                                                                        >
                                                                                            Edit
                                                                                        </button>

                                                                                        <button
                                                                                            type="button"
                                                                                            className="review-delete-button"
                                                                                            onClick={() =>
                                                                                                handleDeleteReview(
                                                                                                    review.review_id,
                                                                                                    game.game_id
                                                                                                )
                                                                                            }
                                                                                            disabled={reviewActionLoading[game.game_id]}
                                                                                        >
                                                                                            Delete
                                                                                        </button>

                                                                                    </div>
                                                                                )}
                                                                            </>

                                                                        )}
                                                                    </article>
                                                                );
                                                            })}
                                                        </div>
                                                )}
                                            </>
                                        )}

                                        {/* Review form only for regular users who own the game */}
                                        {!account ? (
                                            <p className="review-hint">
                                                Log in to write a review.
                                            </p>
                                        ) : account.role === "publisher" ? (
                                            <p className="review-hint">
                                                Publishers cannot leave game reviews.
                                            </p>
                                        ) : !library.some(
                                            item => item.game_id === game.game_id
                                        ) ? (
                                            <p className="review-hint">
                                                Purchase this game to leave a review.
                                            </p>
                                        ) : (
                                            reviews[game.game_id] &&
                                            !reviews[game.game_id].reviews.some(
                                                review => review.username === account.username
                                            ) && (
                                                <form
                                                    className="review-form"
                                                    onSubmit={event =>
                                                        handleReviewSubmit(event, game.game_id)
                                                    }
                                                >
                                                    <h5>Write a review</h5>

                                                    <label>
                                                        Rating

                                                        <select
                                                            name="rating"
                                                            value={
                                                                reviewForms[game.game_id]?.rating ?? "10"
                                                            }
                                                            onChange={event =>
                                                                handleReviewChange(game.game_id, event)
                                                            }
                                                        >
                                                            {[10, 9, 8, 7, 6, 5, 4, 3, 2, 1].map(rating => (
                                                                <option key={rating} value={rating}>
                                                                    {rating} / 10
                                                                </option>
                                                            ))}
                                                        </select>
                                                    </label>

                                                    <label>
                                                        Your review

                                                        <textarea
                                                            name="review_text"
                                                            value={
                                                                reviewForms[game.game_id]?.review_text ?? ""
                                                            }
                                                            onChange={event =>
                                                                handleReviewChange(game.game_id, event)
                                                            }
                                                            maxLength={5000}
                                                            placeholder="Share your thoughts about this game..."
                                                        />
                                                    </label>

                                                    {reviewMessages[game.game_id] && (
                                                        <p className="success-message">
                                                            {reviewMessages[game.game_id]}
                                                        </p>
                                                    )}

                                                    <button
                                                        type="submit"
                                                        disabled={reviewActionLoading[game.game_id]}
                                                    >
                                                        {reviewActionLoading[game.game_id]
                                                            ? "Submitting..."
                                                            : "Submit review"}
                                                    </button>
                                                </form>
                                            )
                                        )}

                                        {/* Message displayed when the user has already reviewed the game */}
                                        {account &&
                                            reviews[game.game_id]?.reviews.some(
                                                review => review.username === account.username
                                            ) && (
                                                <p className="review-hint">
                                                    You have already reviewed this game.
                                                </p>
                                            )}

                                        </section>
                                    )}
                                </div>
                            </article>
                        ))}
                    </div>
                )}
            </section>
        </main>
    );
}

export default App;  // allows another file to import this component
