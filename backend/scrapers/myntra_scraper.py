from playwright.sync_api import sync_playwright
import pandas as pd

products = []

with sync_playwright() as p:

    browser = p.chromium.launch(headless=False)

    page = browser.new_page()

    # SCRAPE MULTIPLE PAGES
    for page_num in range(1, 3):

        url = f"https://www.myntra.com/women-dresses?p={page_num}"

        print(f"\nScraping Page {page_num}")

        page.goto(url)

        page.wait_for_timeout(5000)

        items = page.query_selector_all("li.product-base")

        print(f"Found {len(items)} products")

        for item in items[:10]:

            try:
                brand = item.query_selector(
                    "h3.product-brand"
                ).inner_text()

                name = item.query_selector(
                    "h4.product-product"
                ).inner_text()

                price = item.query_selector(
                    "span.product-discountedPrice"
                ).inner_text()

                image = item.query_selector(
                    "img"
                ).get_attribute("src")

                # PRODUCT URL
                link = item.query_selector(
                    "a"
                ).get_attribute("href")

                product_url = (
                    "https://www.myntra.com/" + link
                )

                products.append({
                    "brand": brand,
                    "name": name,
                    "price": price,
                    "image": image,
                    "product_url": product_url
                })

            except Exception as e:
                print("Error scraping listing:", e)

    print(f"\nCollected {len(products)} products")

    # -----------------------------------
    # OPEN EACH PRODUCT PAGE
    # -----------------------------------

    for product in products:

        print(f"\nOpening: {product['name']}")

        try:
            page.goto(product["product_url"])

            page.wait_for_timeout(3000)

            # RATING
            try:
                rating = page.query_selector(
                    "div.index-overallRating"
                ).inner_text()

            except:
                rating = "No rating"

            # REVIEWS
            try:
                reviews = page.query_selector(
                    "div.product-item-ratingsContainer span"
                ).inner_text()

            except:
                reviews = "No reviews"

            # DESCRIPTION
            try:
                description = page.query_selector(
                    "p.pdp-product-description-content"
                ).inner_text()

            except:
                description = "No description"

            # SAVE DATA
            product["rating"] = rating
            product["reviews"] = reviews
            product["description"] = description

            print(product)

        except Exception as e:
            print("Error opening product page:", e)

    browser.close()

# -----------------------------------
# SAVE CSV
# -----------------------------------

df = pd.DataFrame(products)

df.to_csv("myntra_detailed_products.csv", index=False)

print("\nCSV SAVED SUCCESSFULLY!")
print(df.head())